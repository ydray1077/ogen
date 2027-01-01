#!/usr/bin/env bash
# Load the circulars into knowledge (tags with Claude Haiku, embeds with Cohere). Run on the server, by hand,
# after syncing the circulars to /srv/ogen/circulars. Uses the instance role for Bedrock.
set -euo pipefail
cd /home/ubuntu/ogen
docker compose run --rm -v /srv/ogen/circulars:/circulars:ro knowledge python ingest.py /circulars
