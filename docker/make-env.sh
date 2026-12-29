#!/usr/bin/env bash
# Writes .env next to compose.yaml, with random secrets for this machine. Never overwrites an existing one.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { echo ".env already exists; nothing changed"; exit 0; }
umask 077
r() { openssl rand -hex 24; }
cat > .env <<ENV
POSTGRES_PASSWORD=$(r)
FRONTEND_RECORDS_TOKEN=$(r)
FRONTEND_AGENT_TOKEN=$(r)
AGENT_RECORDS_TOKEN=$(r)
AGENT_KNOWLEDGE_TOKEN=$(r)
RECORDS_KNOWLEDGE_TOKEN=$(r)
SESSION_SECRET=$(r)
ENV
echo "wrote .env"
