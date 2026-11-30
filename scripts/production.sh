#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec docker compose --env-file .env.production -p atlas-production -f docker-compose.production.yml "$@"
