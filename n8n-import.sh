#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
WORKFLOW="$ROOT/n8n/workflow.json"
export MSYS_NO_PATHCONV=1

docker exec -i voice-sales-agent-n8n sh -lc 'cat > /home/node/.n8n/workflow.json' < "$WORKFLOW"
docker exec voice-sales-agent-n8n n8n import:workflow --input=/home/node/.n8n/workflow.json

echo "Workflow importado en n8n."
