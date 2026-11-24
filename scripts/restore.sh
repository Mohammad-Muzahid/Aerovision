#!/usr/bin/env bash
# Restores a backup made by scripts/backup.sh. Stop the API first. The current data/ is kept as
# data.before-restore-<time>/ so a restore can itself be undone.
set -euo pipefail
cd "$(dirname "$0")/.."
src=${1:-$(ls -d backups/*/ 2>/dev/null | sort | tail -1)}
[ -n "${src:-}" ] && [ -d "$src" ] || { echo "No backup found (make backup first)"; exit 1; }
src=${src%/}
if lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then echo "The API is running on port 8000: stop it first"; exit 1; fi
umask 077
start=$(date +%s)
keep="data.before-restore-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$keep"
cp -Rp data/. "$keep/" 2>/dev/null || true
for f in "$src"/*.json "$src"/audit.log "$src"/secret.key "$src"/rag_index.npz; do
  [ -f "$f" ] && cp -p "$f" data/
done
[ -d "$src/tls" ] && rm -rf data/tls && cp -Rp "$src/tls" data/tls
chmod -R go-rwx data "$keep"
url=$(grep -E '^AEROVISION_DATABASE_URL=.+' .env 2>/dev/null | head -1 | cut -d= -f2- || true)
if [ -f "$src/history.dump" ] && [ -n "${url:-}" ]; then
  pg_restore --clean --if-exists --no-owner --dbname="${url/postgresql+psycopg/postgresql}" "$src/history.dump"
fi
echo "Restored $src in $(( $(date +%s) - start )) s (previous data kept in $keep)"
