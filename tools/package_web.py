"""Bundle only Kaplag web source tracked in HEAD. Never read local configuration or uploads."""
from pathlib import Path
import subprocess
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
target = root / "dist" / "Kaplag-Web.zip"
target.parent.mkdir(exist_ok=True)
include = ["app.py", ".python-version", ".env.example", ".gitignore", ".vercelignore",
           "vercel.json", "requirements.txt", "db_init.sql", "kaplag", "public", "templates",
           "docs/upgrade.md", "tests/__init__.py", "tests/init_postgres.py", "tests/test_app.py",
           "tests/test_db_host.py", "tests/browser.py"]
subprocess.run(["git", "archive", "--format=zip", "--prefix=Kaplag-Web/",
                "--output=" + str(target), "HEAD", "--", *include], cwd=root, check=True)
with ZipFile(target, "a") as bundle:
    guide = subprocess.check_output(["git", "show", "HEAD:docs/web-setup.md"], cwd=root)
    bundle.writestr("Kaplag-Web/README.md", guide)
    for name in bundle.namelist():
        path = Path(name)
        if (path.name.startswith(".env") and path.name != ".env.example" or
                path.suffix.lower() in {".sqlite", ".key", ".pem", ".pfx", ".log", ".db"} or
                set(path.parts).intersection({"instance", "uploads", "legacy_uploads", ".vercel", ".git"})):
            raise SystemExit(f"Private file excluded from release: {name}")
    assert bundle.testzip() is None
print(target)
