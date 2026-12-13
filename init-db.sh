#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=pass="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE campus_app LOGIN PASSWORD :'pass';
GRANT CONNECT ON DATABASE campus TO campus_app;
GRANT USAGE,CREATE ON SCHEMA public TO campus_app;
SQL
