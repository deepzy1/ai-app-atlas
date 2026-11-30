# SQLite backup and restoration

Snapshots contain private contacts, CRM notes, password hashes, roadmaps and consent
records. Keep them mode 600 in mode-700 directories. Back up `.env.production`
separately using secure storage. SQLite is not encrypted by this application.
Use encrypted disks/storage and encrypted off-host copies for customer information.

`scripts/sqlite_backup.py` uses SQLite's online backup API, so committed WAL content
is included. It validates database integrity, foreign keys and Atlas table presence,
then atomically publishes a private file. Existing destinations are never overwritten.
Restoration requires a stopped application and absent destination/sidecar files.

## Running production

```bash
cd /opt/ai-app-atlas
sudo bash scripts/backup-production.sh
sudo ls -l backups/
```

The wrapper makes a consistent snapshot in the mounted data volume, copies it to
`backups/atlas-UTC_TIMESTAMP-PID.db`, verifies it on the host, then removes the temporary
volume copy. Only after success does it prune snapshots older than 14 days. Daily
systemd scheduling is in `DEPLOYMENT.md`. Review timer failures and available disk.

A daily schedule gives up to roughly 24 hours of data loss if the host fails between
snapshots; recovery time depends on VM/backup availability. This is a recovery target,
not a measured SLA. Local copies do not protect against boot disk loss or VM reclamation.
Download a verified snapshot through SSH to separate encrypted storage after each backup.
Do not upload to a cloud bucket until its Always Free storage/API quotas are checked.

## Current local service to Oracle: preserve records

The audited current container is `llm_apps-atlas-1`, using `llm_apps_atlas_data`.
Recheck the container/volume names before acting. Execute on your local machine:

```bash
mkdir -p backups
chmod 700 backups
# Copy only the utility, without rebuilding or restarting the running service.
docker cp scripts/sqlite_backup.py llm_apps-atlas-1:/tmp/atlas-sqlite-backup.py
docker exec llm_apps-atlas-1 python /tmp/atlas-sqlite-backup.py backup \
  --database /var/data/atlas.db --output /var/data/oracle-migration.db
docker cp llm_apps-atlas-1:/var/data/oracle-migration.db backups/oracle-migration.db
chmod 600 backups/oracle-migration.db
python3 scripts/sqlite_backup.py verify --database backups/oracle-migration.db
scp -i /path/to/ssh-key backups/oracle-migration.db ubuntu@VM_PUBLIC_IP:/tmp/
```

This is an online snapshot. For final cutover, stop accepting writes on the old
service, make a fresh snapshot with a different filename and repeat the transfer.
Keep the original service's volume and signing secret. Transfer the secret privately
to `.env.production` without committing it. The commands above have been prepared;
this phase does not execute them against real customer data.

On the target, after creating `atlas-production-data` and building the image,
but **before** starting Atlas:

```bash
cd /opt/ai-app-atlas
sudo bash scripts/production.sh run --rm --no-deps -T -v /tmp:/restore:ro atlas \
  python scripts/sqlite_backup.py restore --backup /restore/oracle-migration.db \
  --database /var/data/atlas.db
sudo bash scripts/production.sh up -d --wait --wait-timeout 120
```

For a new empty volume, its directory ownership comes from the image (UID 1000).
If restoring to a pre-existing manually created volume, check ownership before
changing it; the application must be able to write there as UID 1000.

## Restore an existing deployment

First verify the selected snapshot and record the intended recovery point. Restoring
an older snapshot loses subsequent changes. Protect an emergency copy before replacement.
Replace the filename below with the actual verified backup file:

```bash
cd /opt/ai-app-atlas
sudo python3 scripts/sqlite_backup.py verify --database backups/atlas-CHOSEN.db
# Give the non-root restore utility a private, readable input without relaxing backup permissions.
sudo install -o 1000 -g 1000 -m 600 backups/atlas-CHOSEN.db /tmp/atlas-restore-input.db
sudo bash scripts/production.sh stop atlas
# Move the stopped database and BOTH SQLite sidecars into a preserved directory.
sudo bash scripts/production.sh run --rm --no-deps -T atlas python -c \
  'from pathlib import Path; import time; p=Path("/var/data"); d=p/("before-restore-"+str(time.time_ns())); d.mkdir(mode=0o700); [(p/n).rename(d/n) for n in ("atlas.db","atlas.db-wal","atlas.db-shm") if (p/n).exists()]'
sudo bash scripts/production.sh run --rm --no-deps -T \
  -v /tmp/atlas-restore-input.db:/restore/atlas.db:ro atlas python scripts/sqlite_backup.py restore \
  --backup /restore/atlas.db --database /var/data/atlas.db
sudo bash scripts/production.sh up -d --wait --wait-timeout 120
curl --fail http://127.0.0.1:8008/api/health
sudo rm /tmp/atlas-restore-input.db
```

Sign in and verify saved apps, roadmap history, admin enquiry history, qualification,
quotes, follow-ups and expected counts. Keep the displaced database until recovery
is accepted. Backups containing subsequently deleted enquiries remain private until
their retention expires. If an older snapshot is restored, replay recorded privacy
deletions before reopening the service; keep that deletion record outside the backup.

## Repeatable restoration drill

```bash
python3 scripts/sqlite_backup.py restore --backup backups/atlas-CHOSEN.db \
  --database /tmp/atlas-restore-drill.db
python3 scripts/sqlite_backup.py verify --database /tmp/atlas-restore-drill.db
```

Use a new destination for each drill; do not point production at the drill file.
`tests/test_production.py` checks WAL inclusion, exact full-database restoration,
private permissions, rejected overwrites, missing/corrupt input and broken foreign
keys. `scripts/check_phase24_docker.py` verifies a real production-image snapshot
containing user, saved app, progress, preference, opportunity, roadmap and enquiry
records, compares all restored rows, and tests container restart/recreation.
