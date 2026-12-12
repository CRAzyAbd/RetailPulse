#!/usr/bin/env bash
# Quiesce writes first. Restore only into a fresh, network-isolated container.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p data/backups
out=$(mktemp -d data/backups/verification.XXXXXXXX)
source_db() {
    docker compose exec -T db sh -c 'exec psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
}
digest() {
    python3 -c 'import hashlib,sys; print(hashlib.file_digest(sys.stdin.buffer,"sha256").hexdigest())'
}
# All application tables have a unique first column. Include table names even when empty.
cat > "$out/manifest.sql" <<'SQL'
SET TIME ZONE 'UTC';
SELECT format('SELECT %L; COPY (SELECT * FROM %I.%I ORDER BY 1) TO STDOUT;',
              schemaname || '.' || tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname IN ('public', 'uci')
ORDER BY schemaname, tablename
\gexec
SQL
source_db < "$out/manifest.sql" | digest > "$out/source.sha256"
docker compose exec -T db sh -c 'exec pg_dump -Fc --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$out/database.dump"
target=$(POSTGRES_PASSWORD="$(python3 -c 'import secrets;print(secrets.token_hex(32))')" \
    docker run -d --rm --network none -e POSTGRES_PASSWORD postgres:16-alpine)
trap 'docker stop "$target" >/dev/null' EXIT
for attempt in {1..60}; do
    if docker exec "$target" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
    sleep 1
done
docker exec -i "$target" pg_restore --exit-on-error --single-transaction --no-owner --no-acl \
    -U postgres -d postgres < "$out/database.dump"
restored_db() {
    docker exec -i "$target" psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d postgres
}
restored_db < "$out/manifest.sql" | digest > "$out/restored.sha256"
cmp "$out/source.sha256" "$out/restored.sha256"
restored_db < sql/quality.sql > "$out/violations.txt"
if [[ -s "$out/violations.txt" ]]; then
    cat "$out/violations.txt" >&2
    exit 1
fi
echo "Verified PostgreSQL restore in $out"
