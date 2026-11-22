#!/bin/sh
# Міграції БД, потім сервер. Один процес uvicorn: черга аналізів живе в ньому (1 воркер на CPU).
set -e
cd /app
alembic -c backend/alembic.ini upgrade head
exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" \
    --proxy-headers --forwarded-allow-ips='*' --ws-max-size 1048576
