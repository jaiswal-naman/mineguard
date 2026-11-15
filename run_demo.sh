#!/bin/zsh
# Starts the mine PPE dashboard at http://localhost:8000 and opens it.
cd "$(dirname "$0")"
pkill -f "uvicorn app.main:app" 2>/dev/null
APP_ENV=staging ../.venv/bin/uvicorn app.main:app --port 8000 > /tmp/mine-ppe-server.log 2>&1 &
for i in {1..40}; do curl -s -m 1 localhost:8000/api/v1/health >/dev/null && break; sleep 1; done
curl -s localhost:8000/api/v1/health; echo
open http://localhost:8000
