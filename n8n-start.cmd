@echo off
set ROOT=%~dp0
set VOLUME_NAME=voice-sales-agent-n8n-data

docker info >nul 2>nul
if errorlevel 1 (
  echo Docker no esta corriendo. Abre Docker Desktop y vuelve a ejecutar este script.
  exit /b 1
)

docker rm -f voice-sales-agent-n8n >nul 2>nul
docker volume create "%VOLUME_NAME%" >nul
docker run -d --name voice-sales-agent-n8n -p 5678:5678 -e N8N_SECURE_COOKIE=false -e N8N_RUNNERS_ENABLED=false -v "%VOLUME_NAME%:/home/node/.n8n" n8nio/n8n:2.22.6

echo n8n arrancando en http://127.0.0.1:5678
