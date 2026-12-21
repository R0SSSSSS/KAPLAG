"""Regression coverage for Vercel DB_HOST values. All connection data is synthetic."""
import os
import unittest
from unittest.mock import patch

import psycopg

from app import app
from kaplag import db

HOST = "aws-1-ap-southeast-1.pooler.supabase.com"


class EndpointTests(unittest.TestCase):
    def test_host_formats(self):
        for raw in (HOST, HOST + ":6543", HOST + ":6543/postgres", " " + HOST + " ",
                    f'DB_HOST="{HOST}"', f"postgresql://postgres.ref:[YOUR-PASSWORD]@{HOST}:6543/postgres",
                    f"postgres://postgres.ref:{'a'*64}@{HOST}:6543/postgres?sslmode=disable"):
            self.assertEqual(db.database_endpoint(raw, ""), (HOST, 6543))
        self.assertEqual(db.database_endpoint(HOST + ":5432", ""), (HOST, 5432))
        self.assertEqual(db.database_endpoint(HOST + ":5432", "6543"), (HOST, 6543))
        self.assertEqual(db.database_endpoint("::1", "5432"), ("::1", 5432))

    def test_invalid_values_never_reach_dns(self):
        for invalid in ("", "a" * 64 + ".example.org", "invalid..example", "https://project.supabase.co",
                        "user@bad host", HOST + ":0", HOST + ":65536", HOST + ":bad"):
            with self.assertRaises(psycopg.OperationalError):
                db.database_endpoint(invalid, "")

    def test_full_uri_uses_only_endpoint(self):
        settings = dict(DB_HOST=f"postgresql://postgres.ref:{'b'*64}@{HOST}:6543/postgres?sslmode=disable",
                        DB_USER="kaplag_app.ref", DB_NAME="postgres", DB_PORT="",
                        DB_PASSWORD="different", DB_SSL_CA="")
        with patch.dict(os.environ, settings), patch("kaplag.db.psycopg.connect") as connect:
            with app.app_context():
                db.connection()
                args = connect.call_args.kwargs
                self.assertEqual((args["host"], args["port"]), (HOST, 6543))
                self.assertEqual((args["user"], args["password"]), ("kaplag_app.ref", "different"))
                self.assertEqual(args["sslmode"], "require")

    def test_unusable_host_does_not_leak_or_crash(self):
        with patch.dict(os.environ, DB_HOST="postgresql://test:privatevalue@bad..host:6543/postgres"), \
                patch.dict(app.config, TESTING=True, WTF_CSRF_ENABLED=False), \
                patch("kaplag.db.psycopg.connect") as connect, app.test_client() as client:
            response = client.post("/login", data={"email":"sample@example.org", "password":"ignored"})
            self.assertEqual(response.status_code, 503)
            self.assertIn(b"DB01", response.data)
            self.assertNotIn(b"privatevalue", response.data)
            connect.assert_not_called()

    def test_safe_support_codes(self):
        errors = [
            ("Circuit breaker open: too many authentication errors", "DB06"),
            ("password authentication failed", "DB03"),
            ('database "example" does not exist', "DB08"),
            ("permission denied for schema", "DB09"),
            ("max client connections reached", "DB10"),
            ("connection timeout expired", "DB11"),
            ("network is unreachable", "DB12"),
            ("connection refused", "DB13"),
            ("SSL error", "DB14"),
            ("SASL authentication error", "DB15"),
            ("authentication error", "DB16"),
            ("server closed connection unexpectedly", "DB17"),
            ("unknown", "DB00"),
        ]
        with patch.dict(app.config, TESTING=True, WTF_CSRF_ENABLED=False), app.test_client() as client:
            for error, expected in errors:
                failure = psycopg.OperationalError("private-token: " + error)
                with self.subTest(code=expected), patch("kaplag.accounts.db.one", side_effect=failure), \
                        self.assertLogs(app.logger, level="ERROR") as logs:
                    response = client.post("/login", data={"email": "test@example.org"})
                    self.assertEqual(response.status_code, 503)
                    self.assertIn(expected.encode(), response.data)
                    self.assertNotIn(b"private-token", response.data)
                    self.assertNotIn("private-token", str(logs.output))
