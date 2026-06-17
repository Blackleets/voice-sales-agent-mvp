#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
VOLUME_NAME="voice-sales-agent-n8n-data"

if ! docker info >/dev/null 2>&1; then
  echo "Docker no está corriendo. Abre Docker Desktop y vuelve a ejecutar este script."
  exit 1
fi

docker rm -f voice-sales-agent-n8n >/dev/null 2>&1 || true
docker volume create "$VOLUME_NAME" >/dev/null
docker run -d \
  --name voice-sales-agent-n8n \
  -p 5678:5678 \
  -e N8N_SECURE_COOKIE=false \
  -e N8N_RUNNERS_ENABLED=false \
  -v "$VOLUME_NAME:/home/node/.n8n" \
  n8nio/n8n:2.22.6

echo "n8n arrancando en http://127.0.0.1:5678"
