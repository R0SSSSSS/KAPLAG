"""Read only the branch preview's public sign-in screen. No credentials or cookies."""
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

origin = "https://kaplag-git-kaplag-vercel-ross-c7f9.vercel.app"
for path, marker in [("/login", b"Welcome back"), ("/assets/kaplag.css", b"--accent:")]:
    try:
        with urlopen(origin + path, timeout=15) as response:
            content = response.read(100000)
            print(path, response.status, urlsplit(response.url).hostname, response.headers.get_content_type(),
                  "Vercel sign-in:", b"Login" in content and b"Vercel" in content, "Kaplag content:", marker in content,
                  "setup pending:", b"Preview only" in content)
    except HTTPError as err:
        print(path, "HTTP", err.code, "(401 or 403 may require Vercel sign-in)")
    except URLError:
        print(path, "Preview was not reachable from CI")
