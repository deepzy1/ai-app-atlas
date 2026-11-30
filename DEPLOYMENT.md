# AI App Atlas production deployment

Status: local preparation and testing; Oracle deployment and public HTTPS are pending.
See `PHASE2_4.md` for evidence and `ORACLE_CLOUD_SETUP.md` for the account handoff.
Run commands below on the selected VM unless explicitly marked local. Replace example
hostnames, addresses and email addresses with your own values. No script provisions OCI.

## Architecture

Internet → OCI network rules → host Nginx on 80/443 → loopback port 8008 →
one non-root FastAPI/Uvicorn container → external named Docker volume `/var/data`.
SQLite WAL remains suitable for this single-machine, single-worker workload.
Daily verified snapshots go to `backups/`; copy encrypted backups off the VM separately.
Nginx and Certbot run on Ubuntu. No load balancer, managed database or Kubernetes.

## 1. Oracle and SSH prerequisites

Complete `ORACLE_CLOUD_SETUP.md` first. Do not create a paid replacement when A1
capacity is unavailable. Need an Always Free eligible Ubuntu ARM64 VM, confirmed
remaining tenancy allocation, an SSH public key installed, reachable port 22 from
your IP, and port 80/443 ingress. Application port 8008 stays closed publicly.

On your local machine, prepare a source archive without credentials or live databases:

```bash
tar --exclude=.git --exclude=.venv --exclude='.env*' --exclude=tmp \
  --exclude=backups --exclude=graphify-out --exclude=output --exclude=.aws \
  --exclude=.codex --exclude=.agents --exclude='__pycache__' --exclude='.pytest_cache' \
  --exclude='data/*.db*' --exclude=data/.jwt_secret \
  -czf /tmp/ai-app-atlas-source.tgz .
scp -i /path/to/ssh-key /tmp/ai-app-atlas-source.tgz ubuntu@VM_PUBLIC_IP:/tmp/
```

The `.env.production.example` template is excluded by that archive command; transfer
it explicitly (the file contains no secrets):

```bash
scp -i /path/to/ssh-key .env.production.example ubuntu@VM_PUBLIC_IP:/tmp/
ssh -i /path/to/ssh-key ubuntu@VM_PUBLIC_IP
sudo install -d -o ubuntu -g ubuntu -m 750 /opt/ai-app-atlas
tar -xzf /tmp/ai-app-atlas-source.tgz -C /opt/ai-app-atlas
cp /tmp/.env.production.example /opt/ai-app-atlas/
cd /opt/ai-app-atlas
sudo bash scripts/setup-ubuntu.sh
```

The setup script installs Docker from its official Ubuntu apt repository, Nginx and
Certbot and enables their services. Review first on an existing shared VM; it is
intended for a dedicated Ubuntu host and does not remove conflicting packages.
Docker support includes ARM64. [Docker Ubuntu installation](https://docs.docker.com/engine/install/ubuntu/)

## 2. Preserve existing data and configuration

For a new deployment, explicitly create its persistent volume:

```bash
sudo docker volume create atlas-production-data
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production
```

Set `ATLAS_VOLUME=atlas-production-data`, your HTTPS `PUBLIC_ORIGIN`, matching
`ALLOWED_HOSTS` including `127.0.0.1`, and `JWT_SECRET`. For a migration, securely
copy the **existing** signing secret; never print it into chat or committed files.
For a genuinely new installation only, generate a secret with
`openssl rand -hex 48` and put it in the protected environment file.

The existing local service audited on 30 November uses `llm_apps_atlas_data` at
`/var/data`. This is a local snapshot, not an Oracle volume. If converting on the
same machine, use that exact volume name only after a verified backup and stop the
old service before starting production against it. Never run two versions with
independent migration/catalog startup against the same database. Keep the old
image available for rollback. Do not use `docker compose down -v` or volume prune.

To move current records to Oracle, use the consistent snapshot and offline restore
commands in `BACKUP_RESTORE.md`. Do not copy a live SQLite `.db` without its WAL.
Restore **before** starting the new service. Startup adds missing schema fields
and refreshes catalog metadata without dropping customer tables.

## 3. Build and start privately

The production Compose file is standalone. Do not merge it with `docker-compose.yml`.

```bash
sudo bash scripts/production.sh config --quiet
sudo bash scripts/production.sh build --pull
sudo bash scripts/production.sh up -d --wait --wait-timeout 120
curl --fail http://127.0.0.1:8008/api/health
sudo bash scripts/production.sh ps
```

The subnet `172.30.24.0/24` must be unused. Its gateway `172.30.24.1` is the only
trusted forwarding peer for Uvicorn. If changing it, update both IPAM and
`--forwarded-allow-ips` together. Nginx overwrites incoming forwarding headers.
Only loopback callers can use the published port; local host administrators remain
trusted. Keep one worker because application rate limits are held in memory.

## 4. DNS, Nginx and public HTTPS

No domain purchase is assumed. Use a hostname you already control (including a
provider-issued subdomain if available), or obtain one separately after reviewing
its cost. Set an A record for that hostname to the VM public IPv4. Add an AAAA
record only when IPv6 routing and firewall rules are working. Remove stale records.
Do not request a public certificate until DNS resolves correctly from outside OCI.

In these commands, replace `atlas.example.com` and `you@example.com`:

```bash
python3 scripts/render_nginx.py --domain atlas.example.com --port 8008
sudo install -m 644 deploy/generated/atlas-proxy.conf /etc/nginx/snippets/atlas-proxy.conf
sudo install -m 644 deploy/generated/atlas.conf /etc/nginx/sites-available/atlas.conf
# Dedicated new VM: disable Ubuntu's default site to avoid duplicate default listeners.
sudo unlink /etc/nginx/sites-enabled/default
sudo ln -s /etc/nginx/sites-available/atlas.conf /etc/nginx/sites-enabled/atlas.conf
sudo nginx -t
sudo systemctl reload nginx
sudo certbot certonly --webroot -w /var/www/letsencrypt \
  -d atlas.example.com --email you@example.com --agree-tos --no-eff-email
python3 scripts/render_nginx.py --domain atlas.example.com --port 8008 --tls
sudo install -m 644 deploy/generated/atlas.conf /etc/nginx/sites-available/atlas.conf
sudo nginx -t
sudo systemctl reload nginx
```

The bootstrap site serves only ACME challenges; other requests return 503 until
TLS is installed. The final site redirects HTTP to HTTPS, rejects unknown hosts
and sets security headers. Review any existing Nginx sites before installing
default listeners on a shared server. `unlink`/`ln` are one-time setup commands.

Enable automatic certificate reload after successful renewals:

```bash
sudo install -d -m 755 /etc/letsencrypt/renewal-hooks/deploy
sudo install -m 755 deploy/reload-nginx.sh /etc/letsencrypt/renewal-hooks/deploy/atlas-nginx
sudo systemctl enable --now certbot.timer
sudo certbot renew --dry-run --run-deploy-hooks
sudo systemctl list-timers certbot.timer
```

Renewal uses Certbot's saved webroot method. Keep port 80 and the challenge path
reachable. [Certbot renewal hooks](https://eff-certbot.readthedocs.io/en/stable/using.html#renewing-certificates)

## 5. Admin, backups and verification

Create your normal account over HTTPS, then grant its administrator role locally:

```bash
sudo bash scripts/production.sh exec -T atlas python -m backend.admin --email you@example.com
# Sign in again, then visit /admin/leads.
sudo bash scripts/backup-production.sh
sudo install -m 644 deploy/systemd/atlas-backup.service deploy/systemd/atlas-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now atlas-backup.timer
sudo systemctl start atlas-backup.service
sudo journalctl -u atlas-backup.service -n 30
curl --fail --head https://atlas.example.com/
curl --fail https://atlas.example.com/api/health
```

Complete every remote check in `PRODUCTION_CHECKLIST.md`, including restore,
container recreation, VM reboot and external reachability. Docker's restart policy
requires Docker itself to be enabled. An unhealthy container is visible in Compose;
Docker does not automatically restart a merely unhealthy process. Investigate logs.

## Updates, logs and rollback

Before updating: take a verified backup, preserve `.env.production`, record the
current image ID (`sudo docker image inspect ai-app-atlas:production --format '{{.Id}}'`),
and tag that image as `ai-app-atlas:previous`. Transfer new source, rebuild, then
run `sudo bash scripts/production.sh up -d --wait --wait-timeout 120`.
Never delete or recreate the external volume for an update.

```bash
sudo bash scripts/production.sh logs --tail 100 atlas
sudo journalctl -u docker -u nginx --since '1 hour ago'
sudo tail -n 50 /var/log/nginx/atlas-access.log
sudo systemctl list-timers atlas-backup.timer certbot.timer
df -h
```

App logs use route templates, not customer bodies, emails, passwords, cookies,
opportunity tokens or query strings. Raw Uvicorn access logging is disabled.
Nginx access logs omit URLs and client identifiers; restrict root-owned error logs,
which may include request context for severe errors. Ubuntu's Nginx logrotate
configuration should cover `/var/log/nginx/*.log`; verify it on the VM.
Container logs rotate at 10 MB × 3 files.

Rollback code with `sudo docker tag ai-app-atlas:previous ai-app-atlas:production`
then `sudo bash scripts/production.sh up -d --force-recreate --no-build --wait`.
If schema/data rollback is required, stop Atlas and restore the pre-update snapshot
using `BACKUP_RESTORE.md`; preserve the failed database first. Restoration replaces
later writes, so agree on a cutover window and recovery point before migration.
