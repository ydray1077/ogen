#!/usr/bin/env bash
# One-time setup of an Ubuntu 24.04 EC2 instance for Ogen. Run as ubuntu: bash setup-server.sh
# Secrets are generated here, on the server, and never leave it.
set -euo pipefail

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq postgresql-16 postgresql-16-pgvector nginx git curl ca-certificates
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nodejs
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

# Postgres: the ubuntu OS user owns the databases and connects over the local socket (peer auth, no password).
sudo -u postgres psql -qc "DO \$\$BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='ubuntu') THEN CREATE ROLE ubuntu LOGIN; END IF; END\$\$;"
for db in records knowledge; do
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='$db'" | grep -q 1 || sudo -u postgres createdb -O ubuntu "$db"
done
sudo -u postgres psql -qd knowledge -c "CREATE EXTENSION IF NOT EXISTS vector"

# Settings files, owned by ubuntu, mode 600.
sudo install -d -o ubuntu -g ubuntu -m 700 /etc/ogen
if [ ! -f /etc/ogen/records.env ]; then
  TOKEN=$(openssl rand -hex 24); AGENT=$(openssl rand -hex 24); SECRET=$(openssl rand -hex 32)
  umask 077
  cat > /etc/ogen/records.env <<ENV
DATABASE_URL=postgresql+psycopg://ubuntu@/records?host=/var/run/postgresql
SERVICE_TOKENS=frontend:$TOKEN,agent:$AGENT
ENV
  cat > /etc/ogen/frontend.env <<ENV
RECORDS_URL=http://127.0.0.1:8001
RECORDS_SERVICE_TOKEN=$TOKEN
SESSION_SECRET=$SECRET
COOKIE_SECURE=false
ENV
fi

[ -d /home/ubuntu/ogen ] || git clone -q https://github.com/ydray1077/ogen.git /home/ubuntu/ogen

sudo cp /home/ubuntu/ogen/deploy/ogen-records.service /home/ubuntu/ogen/deploy/ogen-frontend.service /etc/systemd/system/
sudo cp /home/ubuntu/ogen/deploy/nginx-ogen.conf /etc/nginx/sites-available/ogen
sudo ln -sf /etc/nginx/sites-available/ogen /etc/nginx/sites-enabled/ogen
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t -q && sudo systemctl reload nginx
sudo systemctl daemon-reload
sudo systemctl enable -q ogen-records ogen-frontend
echo "setup done"
