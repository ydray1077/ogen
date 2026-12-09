#!/usr/bin/env bash
# Load the circulars into knowledge (tags with Claude Haiku, embeds with Cohere). Run on the server, by hand,
# after syncing the circulars to /srv/ogen/circulars. Uses the instance role for Bedrock.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
cd /home/ubuntu/ogen/services/knowledge
set -a; . /etc/ogen/knowledge.env; set +a
uv run --no-dev python ingest.py /srv/ogen/circulars
