"""One PostgreSQL connection per Flask request, compatible with Supavisor."""
import os
import re
from ipaddress import IPv6Address
from urllib.parse import urlsplit

import psycopg
from flask import g
from psycopg.rows import dict_row


def database_endpoint(value, configured_port):
    """Accept a bare host, host:port or Supabase Postgres URI.

    Credentials, database name and options in a URI are deliberately ignored.
    Never put the supplied string in exceptions, logs, or redirects.
    """
    raw = value.strip()
    if raw.lower().startswith("db_host="):
        raw = raw[8:].strip()
    if raw[:1] in ('"', "'") and raw[-1:] == raw[:1]:
        raw = raw[1:-1].strip()
    try:
        if raw == "::1":
            raw = "[::1]"
        if "://" in raw:
            scheme, raw = raw.split("://", 1)
            if scheme.lower() not in {"postgres", "postgresql"}:
                raise ValueError
        # Supabase's copied URI can contain a literal [YOUR-PASSWORD].
        # Remove userinfo before parsing brackets as an IPv6 address.
        authority = re.split(r"[/#?]", raw, maxsplit=1)[0]
        if "@" in raw and "@" not in authority:
            raise ValueError
        endpoint = urlsplit("//" + authority.rsplit("@", 1)[-1])
        host = (endpoint.hostname or "").removesuffix(".")
        if ":" in host:
            host = str(IPv6Address(host))
        elif len(host) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        ):
            raise ValueError
        default_port = endpoint.port if endpoint.port is not None else 6543
        port = int(configured_port.strip() or default_port)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise psycopg.OperationalError("Invalid DB_HOST or DB_PORT") from None
    return host, port


def connection():
    if "db" not in g:
        host, port = database_endpoint(os.getenv("DB_HOST", ""), os.getenv("DB_PORT", ""))
        user = os.getenv("DB_USER", "").strip()
        password = os.getenv("DB_PASSWORD")
        if not (host and user and password):
            raise psycopg.OperationalError("Missing PostgreSQL connection settings")
        local = host in {"127.0.0.1", "localhost", "::1"} and os.getenv("VERCEL") != "1"
        tls = {"sslmode": "disable" if local else "require"}
        if ca := os.getenv("DB_SSL_CA"):
            tls.update(sslrootcert=ca, sslmode="verify-full")
        # The shared transaction pooler may change the backend between commits.
        # Do not rely on session search_path or persistent prepared statements.
        g.db = psycopg.connect(
            host=host, user=user, password=password, port=port,
            dbname=(os.getenv("DB_NAME") or "postgres").strip(),
            connect_timeout=8, prepare_threshold=None, row_factory=dict_row,
            autocommit=False, **tls
        )
    return g.db


def close(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        try:
            if not conn.closed:
                conn.rollback()
        finally:
            conn.close()


def rows(sql, args=()):
    with connection().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def one(sql, args=()):
    with connection().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def write(sql, args=()):
    with connection().cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount


def log(action, actor, item_id):
    write("INSERT INTO kaplag.logs (action, actor, item_id) VALUES (%s, %s, %s)",
          (action, actor, item_id))


def commit():
    connection().commit()
