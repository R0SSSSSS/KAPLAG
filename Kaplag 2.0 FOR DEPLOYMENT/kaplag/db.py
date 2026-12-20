"""One PostgreSQL connection per Flask request, compatible with Supavisor."""
import os

import psycopg
from flask import g
from psycopg.rows import dict_row


def connection():
    if "db" not in g:
        host = os.getenv("DB_HOST", "").strip()
        user = os.getenv("DB_USER", "").strip()
        password = os.getenv("DB_PASSWORD")
        if not (host and user and password):
            raise psycopg.OperationalError("Missing PostgreSQL connection settings")
        try:
            port = int((os.getenv("DB_PORT") or "").strip() or "6543")
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise psycopg.OperationalError("Invalid DB_PORT") from None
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
