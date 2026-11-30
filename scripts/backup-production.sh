#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p backups
chmod 700 backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
snapshot="/var/data/backup-${stamp}.db"
destination="backups/atlas-${stamp}.db"
cleanup() { bash scripts/production.sh exec -T atlas python -c 'import pathlib,sys; pathlib.Path(sys.argv[1]).unlink(missing_ok=True)' "$snapshot" >/dev/null 2>&1 || true; }
trap cleanup EXIT
bash scripts/production.sh exec -T atlas python scripts/sqlite_backup.py backup --database /var/data/atlas.db --output "$snapshot"
bash scripts/production.sh cp "atlas:${snapshot}" "${destination}.partial"
chmod 600 "${destination}.partial"
python3 scripts/sqlite_backup.py verify --database "${destination}.partial"
mv "${destination}.partial" "$destination"
echo "Verified backup: $destination"
# Retain 14 days only after a new snapshot has passed validation.
find backups -maxdepth 1 -name 'atlas-*.db' -type f -mtime +14 -delete
