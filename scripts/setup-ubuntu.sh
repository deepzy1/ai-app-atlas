#!/usr/bin/env bash
# Run only on the chosen Oracle Ubuntu VM after its Always Free review.
set -euo pipefail
if [[ $EUID -ne 0 ]]; then echo 'Run with sudo on the target VM.' >&2; exit 1; fi
. /etc/os-release
if [[ "$ID" != ubuntu ]]; then echo 'This script requires Ubuntu.' >&2; exit 1; fi
apt-get update
apt-get install -y ca-certificates curl nginx certbot python3
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker nginx certbot.timer
install -d -m 0755 /var/www/letsencrypt /etc/nginx/snippets
echo 'Host packages ready. Continue in DEPLOYMENT.md; no cloud resources were created.'
