#!/usr/bin/env bash
# Deploy a commit on the server. Usage: bash deploy/deploy.sh <git-sha-or-branch>
set -euo pipefail
REF="${1:-origin/main}"
export PATH="$HOME/.local/bin:$PATH"
cd /home/ubuntu/ogen
git fetch -q origin
git reset -q --hard "$REF"

cd services/records
uv sync -q --locked --no-dev
set -a; . /etc/ogen/records.env; set +a
uv run --no-dev python seed.py
cd ../frontend
npm ci --silent
set -a; . /etc/ogen/frontend.env; set +a
npm run build --silent >/tmp/ogen-build.log 2>&1 || { tail -30 /tmp/ogen-build.log; exit 1; }

sudo systemctl restart ogen-records ogen-frontend
for i in $(seq 1 30); do
  curl -fsS http://127.0.0.1:8001/health >/dev/null 2>&1 && curl -fsS -o /dev/null http://127.0.0.1/login && break
  sleep 1
done
curl -fsS http://127.0.0.1:8001/health
curl -fsS -o /dev/null -w "frontend %{http_code}\n" http://127.0.0.1/login
echo "deployed $(git rev-parse --short HEAD)"
