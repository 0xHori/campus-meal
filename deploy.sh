#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
docker compose version >/dev/null
umask 077
if [[ ! -e .env ]]; then
  printf 'POSTGRES_PASSWORD=%s\nAPP_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" >.env
fi
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose exec -T app python check_db.py
docker compose exec -T app python smoke.py
docker compose exec -T app python check_reference.py
docker compose port app 8765
if sudo -n systemctl reload caddy 2>/dev/null; then echo 'caddy reloaded'; else echo 'caddy reload skipped'; fi
