@echo off
set ROOT=%~dp0
set WORKFLOW=%ROOT%n8n\workflow.json

type "%WORKFLOW%" | docker exec -i voice-sales-agent-n8n sh -lc "cat > /home/node/.n8n/workflow.json"
docker exec voice-sales-agent-n8n n8n import:workflow --input=/home/node/.n8n/workflow.json

echo Workflow importado en n8n.
