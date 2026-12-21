"""Run against a disposable local PostgreSQL database named kaplag_test only."""
import io
import json
import os
import re
import unittest
from unittest.mock import patch
from uuid import uuid4

from PIL import Image
from app import app
from kaplag import db


class Screens(unittest.TestCase):
    def test_bad_port(self):
        with patch.dict(os.environ, DB_PORT="invalid"), app.test_client() as client:
            app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
            self.addCleanup(app.config.update, WTF_CSRF_ENABLED=True)
            response = client.post("/login", data={"email":"test@example.org", "password":"abc"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(client.get("/login").status_code, 200)

    def test_public(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=True)
        with app.test_client() as client:
            for path in ("/login", "/register", "/admin/login", "/forgot-password",
                         "/assets/kaplag.css", "/assets/find.svg", "/assets/kaplag.js"):
                with client.get(path) as response:
                    self.assertEqual(response.status_code, 200, path)
            self.assertEqual(client.post("/login", data={}).status_code, 400)
            with patch("kaplag.db.connection", side_effect=AssertionError("Guest home used the database")):
                home = client.get("/?q=example")
                self.assertEqual(home.status_code, 200)
                self.assertIn(b"Community lost", home.data)
                self.assertIn(b"/manifest.webmanifest", home.data)
                self.assertIn("no-store", home.headers["Cache-Control"])
                for path in ("/profile", "/report", "/item/1", "/claim/1"):
                    self.assertEqual(client.get(path).location, "/login", path)
                self.assertEqual(client.post("/report").location, "/login")
            self.assertEqual(client.get("/admin").location, "/admin/login")
            self.assertEqual(client.get("/uploads/private.jpg").status_code, 302)
            for template in app.jinja_env.list_templates():
                app.jinja_env.get_template(template)

    def test_install_assets(self):
        with app.test_client() as client:
            for path in ("/sw.js", "/offline.html", "/assets/install.js", "/assets/install.css",
                         "/assets/reunion.svg", "/assets/landing.css"):
                with client.get(path) as response:
                    self.assertEqual(response.status_code, 200, path)
            with client.get("/manifest.webmanifest") as response:
                manifest = json.loads(response.data)
            self.assertEqual(manifest["start_url"], "/")
            self.assertEqual(manifest["display"], "standalone")
            self.assertEqual(manifest["scope"], "/")
            self.assertTrue({"192x192", "512x512"} <= {i["sizes"] for i in manifest["icons"]})
            for icon in manifest["icons"] + [{"src":"/assets/kaplag-180.png", "sizes":"180x180"}]:
                with client.get(icon["src"]) as response:
                    with Image.open(io.BytesIO(response.data)) as img:
                        self.assertEqual(img.format, "PNG")
                        self.assertEqual(f"{img.width}x{img.height}", icon["sizes"])
                        img.load()


@unittest.skipUnless(os.getenv("DB_NAME") == "kaplag_test" and
                     os.getenv("DB_HOST") in ("localhost", "127.0.0.1"), "Local test DB required")
class Reports(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        self.addCleanup(app.config.update, WTF_CSRF_ENABLED=True)
        self.client = app.test_client()
        self.email = uuid4().hex + "@example.org"
        self.password = uuid4().hex
        self.credentials = dict(email=self.email, password=self.password)
        self.client.post("/register", data=dict(name="Ana", **self.credentials))
        self.assertEqual(self.client.post("/login", data=self.credentials).location, "/")

    def test_registration_with_url_pasted_as_host(self):
        url = "postgresql://ignored:" + ("b" * 64) + "@127.0.0.1:5432/postgres"
        with patch.dict(os.environ, DB_HOST=url, DB_PORT=""):
            browser = app.test_client()
            credentials = dict(email=uuid4().hex + "@example.org", password=uuid4().hex)
            created = browser.post("/register", data=dict(name="Test User", **credentials))
            self.assertEqual(created.location, "/login")
            self.assertEqual(browser.post("/login", data=credentials).location, "/")

    def test_landing_flow(self):
        for status in ("lost", "found"):
            client = app.test_client()
            info = dict(email=uuid4().hex + "@example.org", password=uuid4().hex)
            signup = client.post("/register?report=" + status, data=dict(name="Ana", **info))
            self.assertEqual(signup.location, "/login?report=" + status)
            result = client.post(signup.location, data=info)
            self.assertEqual(result.location, "/report?status=" + status)
            self.assertIn(b"Community board", client.get("/").data)
        unsafe = app.test_client().post("/login?report=https://example.org", data=self.credentials)
        self.assertEqual(unsafe.location, "/")

    def test_dupe_and_limited_role(self):
        other = app.test_client()
        duplicate = dict(self.credentials, name="Alternate")
        duplicate["email"] = self.email.upper()
        result = other.post("/register", data=duplicate)
        self.assertIn(b"already registered", result.data)
        with app.app_context():
            self.assertEqual(db.one("SELECT current_user AS who")["who"], "kaplag_app")
            self.assertIsNone(db.connection().prepare_threshold)
            self.assertFalse(db.one("SELECT has_schema_privilege(current_user, "
                                    "'kaplag', 'CREATE') AS allowed")["allowed"])
            self.assertFalse(db.one("SELECT has_table_privilege(current_user, "
                                    "'kaplag.logs', 'DELETE') AS allowed")["allowed"])
            self.assertEqual(db.one("SELECT count(*) AS total FROM pg_tables "
                                    "WHERE schemaname='kaplag' AND rowsecurity")["total"], 5)
            self.assertEqual(db.one("SELECT count(*) AS total FROM kaplag.users WHERE email=%s",
                                    (self.email,))["total"], 1)

    @patch("kaplag.reports.send", return_value=False)
    def test_lifecycle(self, _mail):
        c = self.client
        for page in ("/", "/report", "/profile", "/choose_admin", "/admin2_help"):
            self.assertEqual(c.get(page).status_code, 200, page)
        self.assertEqual(c.get("/admin").status_code, 302)
        photo = io.BytesIO()
        Image.new("RGB", (80, 40), "blue").save(photo, "PNG")
        photo.seek(0)
        title = "Bag " + uuid4().hex
        report = dict(title=title, category="Bags", description="Navy bag",
                      status="found", location="Library", reporter_name="Ana",
                      reporter_contact=self.email)
        bad = dict(report, image=(io.BytesIO(b"invalid"), "bag.png"))
        self.assertEqual(c.post("/report", data=bad).status_code, 400)
        result = c.post("/report", data=dict(report, image=(photo, "bag.png")), follow_redirects=True)
        self.assertIn(title.encode(), result.data)
        with app.app_context():
            item = db.one("SELECT id,image FROM kaplag.items WHERE title=%s", (title,))
        number = item["id"]
        detail, claim = f"/item/{number}", f"/claim/{number}"
        photo_url = "/uploads/" + item["image"]
        self.assertNotIn(title.encode(), c.get("/").data)
        self.assertEqual(c.get(detail).status_code, 200)
        other = app.test_client()
        other_login = dict(email=uuid4().hex + "@example.org", password=uuid4().hex)
        other.post("/register", data=dict(name="Sam", **other_login))
        other.post("/login", data=other_login)
        self.assertEqual(other.get(detail).status_code, 404)
        self.assertEqual(other.get(photo_url).status_code, 404)
        admin = app.test_client()
        with patch.dict(os.environ, ADMIN_USERNAME="test", ADMIN_PASSWORD=self.password):
            page = admin.post("/admin/login", data=dict(username="test", password=self.password),
                              follow_redirects=True)
        self.assertIn(title.encode(), page.data)
        self.assertEqual(admin.get(claim).status_code, 403)
        admin.post(f"/admin/approve/{number}")
        self.assertIn(title.encode(), other.get("/?q=library&status=found&category=Bags").data)
        self.assertNotIn(title.encode(), other.get("/?status=lost").data)
        self.assertEqual(other.get(photo_url).mimetype, "image/jpeg")
        self.assertEqual(other.get(claim).status_code, 200)
        closed = other.post(claim, data={"claimant_name":"Sam","confirmed":"on"}, follow_redirects=True)
        self.assertIn(b"Email was not delivered", closed.data)
        self.assertNotIn(title.encode(), c.get("/").data)
        c.post(claim, data={"claimant_name":"Ana","confirmed":"on"})
        self.assertIn(b"Sam", c.get(detail).data)
        self.assertIn(b"Closed report", admin.get("/admin/logs").data)
        admin.post(f"/admin/delete/{number}")
        self.assertEqual(c.get(detail).status_code, 404)
        with app.app_context():
            self.assertIsNone(db.one("SELECT filename FROM kaplag.item_photos WHERE filename=%s", (item["image"],)))

    @patch("kaplag.accounts.send")
    def test_reset(self, mock_mail):
        c = self.client
        c.post("/logout")
        c.post("/forgot-password", data={"email": self.email})
        with app.app_context():
            db.write("UPDATE kaplag.password_resets SET expires=0 WHERE user_id="
                     "(SELECT id FROM kaplag.users WHERE email=%s)", (self.email,))
            db.commit()
        c.post("/forgot-password", data={"email": self.email})
        self.assertEqual(mock_mail.call_count, 2)
        code = re.search(r"[0-9]{6}", mock_mail.call_args.args[2]).group()
        self.assertIn(b"Verification code", c.get("/verify-reset-code").data)
        self.assertIn(b"invalid", c.post("/verify-reset-code", data={"code":"bad"}).data)
        self.assertEqual(c.post("/verify-reset-code", data={"code":code}).location, "/reset-password")
        self.assertEqual(c.get("/reset-password").status_code, 200)
        new_password = uuid4().hex
        c.post("/reset-password", data=dict(password=new_password, confirm_password=new_password))
        self.assertEqual(c.post("/login", data=self.credentials).status_code, 200)
        self.assertEqual(c.post("/login", data=dict(email=self.email, password=new_password)).location, "/")
