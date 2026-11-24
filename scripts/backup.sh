#!/usr/bin/env bash
# Backs up everything needed to rebuild the platform's state: data/*.json, data/audit.log, data/secret.key,
# data/tls, and (when configured) the PostgreSQL history as a pg_dump. Output: backups/<UTC time>/ (owner-only).
set -euo pipefail
cd "$(dirname "$0")/.."
stamp=$(date -u +%Y%m%dT%H%M%SZ)
dest="backups/$stamp"
umask 077
mkdir -p "$dest"
start=$(date +%s)
for f in data/*.json data/audit.log data/secret.key data/rag_index.npz; do
  [ -f "$f" ] && cp -p "$f" "$dest/"
done
[ -d data/tls ] && cp -Rp data/tls "$dest/tls"
chmod -R go-rwx "$dest"
url=$(grep -E '^AEROVISION_DATABASE_URL=.+' .env 2>/dev/null | head -1 | cut -d= -f2- || true)
if [ -n "${url:-}" ]; then
  pg_dump --no-owner --format=custom --dbname="${url/postgresql+psycopg/postgresql}" --file="$dest/history.dump"
fi
echo "Backup: $dest ($(du -sh "$dest" | cut -f1), $(( $(date +%s) - start )) s)"
