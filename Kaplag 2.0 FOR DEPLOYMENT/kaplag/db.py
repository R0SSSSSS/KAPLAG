"""One connection per request. A write and its activity log commit together."""
import os
import mysql.connector
from flask import g


def connection():
    if "db" not in g:
        tls = {}
        if ca := os.getenv("DB_SSL_CA"):
            tls.update(ssl_ca=ca, ssl_verify_cert=True, ssl_verify_identity=True)
        try:
            port = int((os.getenv("DB_PORT") or "").strip() or "3306")
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise mysql.connector.Error("Invalid DB_PORT") from None
        if not all(os.getenv(key) for key in ("DB_HOST", "DB_USER", "DB_NAME", "DB_PASSWORD")):
            raise mysql.connector.Error("Missing database settings")
        g.db = mysql.connector.connect(
            host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],
            port=port, connection_timeout=8,
            charset="utf8mb4", autocommit=False, **tls
        )
    return g.db


def close(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def rows(sql, args=()):
    with connection().cursor(dictionary=True, buffered=True) as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def one(sql, args=()):
    return next(iter(rows(sql, args)), None)


def write(sql, args=()):
    with connection().cursor() as cur:
        cur.execute(sql, args)
        return cur.lastrowid if sql.startswith("INSERT") else cur.rowcount


def log(action, actor, item_id):
    write("INSERT INTO logs (action, user, item_id) VALUES (%s, %s, %s)",
          (action, actor, item_id))


def commit():
    connection().commit()
