"""Refresh or check the tracked runtime files of the standalone Vercel project."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path("Kaplag 2.0 FOR DEPLOYMENT")
RUNTIME = ("app.py", ".python-version", "requirements.txt", "vercel.json",
           "kaplag", "templates", "public")


def tracked(*paths):
    listing = subprocess.check_output(
        ["git", "ls-files", "-z", "--", *paths], cwd=ROOT
    ).decode("utf-8")
    return {Path(name) for name in listing.split("\0") if name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = tracked(*RUNTIME)
    current = {path.relative_to(TARGET) for path in tracked(TARGET)}
    errors = []
    for path in sorted(expected):
        src, dst = ROOT / path, ROOT / TARGET / path
        if src.is_symlink() or dst.is_symlink() or any(
            parent.is_symlink() for parent in [ROOT / TARGET, *dst.parents]
        ):
            raise SystemExit(f"Expected regular files and folders: {path}")
        data = src.read_bytes()
        if dst.is_file() and dst.read_bytes() == data:
            continue
        if args.check:
            errors.append(f"Missing or outdated: {path}")
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            print(f"Updated {path}")
    errors.extend(f"Obsolete deployment file: {p}" for p in sorted(current - expected))
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified {len(expected)} runtime files in {TARGET}")


if __name__ == "__main__":
    main()
