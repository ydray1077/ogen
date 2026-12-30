#!/usr/bin/env bash
# Deploy a commit on the server. Usage: bash deploy/deploy.sh <git-sha-or-branch>
set -euo pipefail
REF="${1:-origin/main}"
export PATH="$HOME/.local/bin:$PATH"
cd /home/ubuntu/ogen
git fetch -q origin
git reset -q --hard "$REF"

sudo cp deploy/ogen-*.service /etc/systemd/system/ && sudo systemctl daemon-reload
sudo cp deploy/nginx-ogen.conf /etc/nginx/sites-available/ogen && sudo nginx -t -q && sudo systemctl reload nginx
# Records reaches knowledge for the school regulations: one service token, made once, kept in the env files.
if ! sudo grep -q '^KNOWLEDGE_TOKEN=' /etc/ogen/records.env; then
  TOK=$(openssl rand -hex 24)
  sudo sed -i "s/^SERVICE_TOKENS=\(.*\)$/SERVICE_TOKENS=\1,records:$TOK/" /etc/ogen/knowledge.env
  printf 'KNOWLEDGE_URL=http://127.0.0.1:8002\nKNOWLEDGE_TOKEN=%s\n' "$TOK" | sudo tee -a /etc/ogen/records.env >/dev/null
fi
for svc in records knowledge agent; do (cd services/$svc && uv sync -q --locked --no-dev); done
(cd services/agent && uv run --no-dev python get_names_model.py)
(cd services/records && set -a && . /etc/ogen/records.env && set +a && uv run --no-dev python seed.py)
(cd services/knowledge && set -a && . /etc/ogen/knowledge.env && set +a && uv run --no-dev python -c "import db; db.init_schema()")
cd services/frontend
npm ci --silent
set -a; . /etc/ogen/frontend.env; set +a
npm run build --silent >/tmp/ogen-build.log 2>&1 || { tail -30 /tmp/ogen-build.log; exit 1; }

sudo systemctl restart ogen-records ogen-knowledge ogen-agent ogen-agent-worker ogen-frontend
for i in $(seq 1 40); do
  curl -fsS http://127.0.0.1:8001/health >/dev/null 2>&1 && curl -fsS http://127.0.0.1:8002/health >/dev/null 2>&1 \
    && curl -fsS http://127.0.0.1:8003/health >/dev/null 2>&1 && curl -fsS -o /dev/null http://127.0.0.1/login && break
  sleep 1
done
for p in 8001 8002 8003; do curl -fsS http://127.0.0.1:$p/health; echo " :$p"; done
curl -fsS -o /dev/null -w "frontend %{http_code}\n" http://127.0.0.1/login
echo "deployed $(git rev-parse --short HEAD)"
