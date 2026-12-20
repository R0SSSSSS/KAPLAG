"""Confirm production can process CSRF-protected forms without creating an account.

Both submissions contain only the form's CSRF token. Registration must reject
the missing fields. Login looks up the empty address and must return the form.
Never print page content, cookies or tokens.
"""
import re
from http.cookiejar import CookieJar
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request

ORIGIN = "https://kaplag.vercel.app"


class Csrf(HTMLParser):
    token = ""

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "input" and values.get("name") == "csrf_token":
            self.token = values["value"]


def submit(path, expected):
    url = ORIGIN + path
    browser = build_opener(HTTPCookieProcessor(CookieJar()))
    parser = Csrf()
    with browser.open(url, timeout=20) as page:
        parser.feed(page.read().decode())
        assert page.url == url and parser.token, "Missing Kaplag form"
    data = urlencode({"csrf_token": parser.token}).encode()
    try:
        result = browser.open(Request(url, data=data, headers={"Referer": url, "Origin": ORIGIN}), timeout=20)
    except HTTPError as err:
        result = err
    with result:
        body = result.read()
        marker = re.search(rb"\(DB[0-9]{2}\)", body)
        print(path, result.status, "support code:", marker.group().decode() if marker else "-", "expected message:", expected in body,
              "database unavailable:", b"reach the records" in body,
              "request:", result.headers.get("x-vercel-id", "-"))
        return result.status == 200 and expected in body


checks = [submit("/register", b"Enter your name, a valid email"),
          submit("/login", b"Check your email and password")]
if not all(checks):
    raise SystemExit("Production did not process both forms as expected")
