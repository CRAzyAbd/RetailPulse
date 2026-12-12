#!/usr/bin/env bash
# Run from a checkout on macOS or Linux. Preserve local inputs and credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
docker info >/dev/null
docker compose version
if [[ ! -x .venv/bin/python ]]; then
    python_bin="${PYTHON:-python3}"
    "$python_bin" -c 'import sys; assert (3,11) <= sys.version_info[:2] <= (3,13), "Use Python 3.11 through 3.13"'
    "$python_bin" -m venv .venv
fi
py=.venv/bin/python
"$py" -m pip install -e .
"$py" - <<'PY'
import secrets
from pathlib import Path
from retailpulse.config import database_url

env = Path(".env")
if not env.exists():
    template = Path(".env.example").read_text()
    with env.open("x") as stream:
        stream.write(template.replace("PASSWORD=", "PASSWORD=" + secrets.token_hex(24)))
url = database_url()
if url.host != "127.0.0.1" or url.database != "retailpulse" or url.username != "retailpulse":
    raise SystemExit("Demo requires local host 127.0.0.1, database and user retailpulse.")
PY
if [[ ! -d data/sample ]]; then
    "$py" -m retailpulse.sample
fi
docker compose up -d --wait db
"$py" -m retailpulse
"$py" -m retailpulse.analytics
