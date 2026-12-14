#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f .env ]]; then set -a; source ./.env; set +a; fi
export LIVE_RELOAD="${LIVE_RELOAD:-1}"
py="${PYTHON:-python3}"
if [[ -x .venv/bin/python ]]; then py=.venv/bin/python; fi
if ! "$py" -c 'import passwords,storage; storage.PG and __import__("psycopg")' 2>/dev/null; then
  "$py" -m venv .venv
  py=.venv/bin/python
  "$py" -m pip install -r requirements.txt
fi
if [[ -z "${REF_URL:-}" ]]; then
  "$py" reference.py &
  ref=$!
  trap 'kill "$ref" 2>/dev/null || true' EXIT
  sleep 0.4
  kill -0 "$ref" || { echo "Reference service failed. Check REF_PORT."; exit 1; }
  export REF_URL="http://127.0.0.1:${REF_PORT:-8766}/lookup"
fi
"$py" server.py
