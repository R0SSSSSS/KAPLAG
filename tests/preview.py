"""Check the public preview without following redirects into Vercel sign-in."""
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

origin = "https://kaplag-git-kaplag-vercel-ross-c7f9.vercel.app"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check():
    opener = build_opener(NoRedirect)
    for path, marker in [("/login", b"Welcome back"), ("/assets/kaplag.css", b"--accent:")]:
        try:
            with opener.open(origin + path, timeout=15) as response:
                if response.status != 200 or marker not in response.read(100000):
                    raise SystemExit(f"{path}: unexpected content from preview")
                print("Verified Kaplag response:", path)
        except HTTPError as err:
            host = urlsplit(err.headers.get("Location", "")).hostname
            if err.code in (401, 403) or (300 <= err.code < 400 and host == "vercel.com"):
                return "Preview access is protected. Live runtime was not tested."
            raise SystemExit(f"{path}: HTTP {err.code} (request {err.headers.get('x-vercel-id','unknown')})")
        except URLError:
            return "Preview unreachable. Live runtime was not tested."
    return None


if __name__ == "__main__":
    warning = check()
    if warning:
        print("::warning::" + warning)
    if report := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(report).open("a", encoding="utf-8") as summary:
            print("### Branch preview", file=summary)
            print(warning or "Verified the sign-in page and stylesheet.", file=summary)
