#!/usr/bin/env bash
# One-time setup of a new Ubuntu 24.04 EC2 instance for Ogen. Run as ubuntu, with the operator's values (not secrets):
#   QUEUE_URL=https://sqs... SNS_TOPIC_ARN=arn:aws:sns:... bash setup-server.sh
# Secrets are generated here, on the server, and never leave it. AWS access is the instance's IAM role, and the
# metadata response hop limit must be 2, or containers cannot use the role (docs/docker-server.md, step 4).
set -euo pipefail
: "${QUEUE_URL:?the SQS queue of the assessments}"

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nginx git curl ca-certificates
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
sudo install -d -o ubuntu -g ubuntu /srv/ogen/circulars

[ -d /home/ubuntu/ogen ] || git clone -q https://github.com/ydray1077/ogen.git /home/ubuntu/ogen
cd /home/ubuntu/ogen
bash docker/make-env.sh
grep -q '^COMPOSE_FILE=' .env || cat >> .env <<ENV
QUEUE_URL=$QUEUE_URL
SNS_TOPIC_ARN=${SNS_TOPIC_ARN:-}
COMPOSE_FILE=compose.yaml:compose.server.yaml
REGISTRY=ghcr.io/ydray1077/
ENV

sudo cp deploy/nginx-ogen.conf /etc/nginx/sites-available/ogen
sudo ln -sf /etc/nginx/sites-available/ogen /etc/nginx/sites-enabled/ogen
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t -q && sudo systemctl reload nginx
echo "setup done. Log out and in again, then: bash /home/ubuntu/ogen/deploy/deploy.sh"
echo "For Langfuse, add LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to /home/ubuntu/ogen/.env first."
