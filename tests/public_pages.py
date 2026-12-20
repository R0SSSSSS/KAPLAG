"""Read-only public smoke check. Do not submit forms, follow auth redirects or log page content."""
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

ORIGIN = "https://kaplag.vercel.app"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def inspect_public_pages():
    opener = build_opener(NoRedirect)
    for path in ("/", "/login", "/register", "/assets/kaplag.css"):
        try:
            try:
                response = opener.open(ORIGIN + path, timeout=15)
            except HTTPError as error:
                response = error
            with response:
                body = response.read(100000)
                status = response.getcode()
                dest = urlsplit(response.headers.get("location", ""))
                print(path, status,
                      "login redirect:", dest.path == "/login",
                      "auth form:", b"csrf_token" in body,
                      "setup pending:", b"Preview only" in body or b"Sign-in is paused" in body,
                      "Kaplag CSS:", b"--accent:" in body,
                      "invocation failed:", b"FUNCTION_INVOCATION_FAILED" in body,
                      "request:", response.headers.get("x-vercel-id", "-"))
                if status >= 400:
                    print(f"::warning::Production {path} returned HTTP {status}.")
                elif b"Preview only" in body:
                    print(f"::warning::Production {path} has account setup pending.")
        except (URLError, TimeoutError):
            print(f"::warning::Unable to check production {path}.")


if __name__ == "__main__":
    inspect_public_pages()
