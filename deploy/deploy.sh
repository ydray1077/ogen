#!/usr/bin/env bash
# Put a commit on the live server: pull its images from GitHub's registry and replace the containers that changed.
# Usage: bash deploy/deploy.sh [commit]   (default: the newest on main). An older commit takes the server back to it.
set -euo pipefail
cd /home/ubuntu/ogen
git fetch -q origin
git reset -q --hard "${1:-origin/main}"
TAG=$(git rev-parse HEAD)

sudo cp deploy/nginx-ogen.conf /etc/nginx/sites-available/ogen && sudo nginx -t -q && sudo systemctl reload nginx

# Pulled before anything changes: if an image is missing, the version that runs now keeps running.
TAG=$TAG docker compose pull -q
# Remembered in .env, so "docker compose up -d" by hand runs this version too.
sed -i '/^TAG=/d' .env && echo "TAG=$TAG" >> .env
docker compose up -d --wait --wait-timeout 180 --no-build --remove-orphans \
  || { docker compose ps -a; docker compose logs --no-color --tail 40; exit 1; }

# The worker answers no requests, so it has no health check: it must still be running after a while, without restarts.
sleep 15
[ "$(docker inspect -f '{{.State.Running}} {{.RestartCount}}' "$(docker compose ps -aq worker)")" = "true 0" ] \
  || { echo "the worker does not stay up"; docker compose logs --no-color --tail 40 worker; exit 1; }
curl -fsS -o /dev/null -w "site %{http_code}\n" http://127.0.0.1/login

docker image prune -af >/dev/null    # older versions; the disk is small, and the registry keeps them all
docker compose ps --format 'table {{.Service}}\t{{.Status}}'
echo "deployed ${TAG:0:7}"
