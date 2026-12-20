"""CI only. No URL or host is taken from a user's environment."""
import os
from pathlib import Path

import psycopg

if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("DB_NAME") != "kaplag_test":
    raise SystemExit("Only for a disposable local CI service")

with psycopg.connect(host="127.0.0.1", dbname="kaplag_test", port=5432,
                     user="postgres", password="disposable", autocommit=True) as conn:
    script = Path("db_init.sql").read_text(encoding="utf-8")
    cur = conn.execute(script, prepare=False)
    while cur.nextset():
        pass
    assert [field.name for field in cur.description] == ["DB_PASSWORD", "SECRET_KEY"]
    password, secret = cur.fetchone()
    assert len(password) == len(secret) == 64 and password != secret
    print("::add-mask::" + password)
    print("::add-mask::" + secret)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as out:
        print("DB_PASSWORD=" + password, file=out)
        print("SECRET_KEY=" + secret, file=out)
    try:
        conn.execute(script, prepare=False)
    except psycopg.errors.DuplicateSchema:
        conn.execute("ROLLBACK")
    else:
        raise AssertionError("Setup should stop before changing existing data")
print("Initialized private schema and checked duplicate-install refusal")
