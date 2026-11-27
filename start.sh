#!/bin/bash
set -e
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.example .env
fi

mkdir -p api/data

# Start API
cd api
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!
cd ..

# Start web
cd web
npm run dev &
WEB_PID=$!
cd ..

echo "API: http://localhost:8000"
echo "Web: http://localhost:5173"
echo "Stop with Ctrl+C"

trap "kill $API_PID $WEB_PID 2>/dev/null || true" EXIT
wait
