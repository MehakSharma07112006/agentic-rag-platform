#!/usr/bin/env bash
# Start backend (FastAPI :8000) and frontend (Next.js :3000) locally, no Docker.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "==> Backend deps"
cd "$ROOT/backend"
python -m venv .venv 2>/dev/null || true
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

echo "==> Starting backend on http://localhost:8000"
uvicorn app.main:app --host 0.0.0.0 --port 8000 &
BACK_PID=$!

echo "==> Frontend deps"
cd "$ROOT/frontend"
npm install
echo "==> Starting frontend on http://localhost:3000"
NEXT_PUBLIC_API_BASE=http://localhost:8000 npm run dev &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null" EXIT
echo ""
echo "Open http://localhost:3000  (API docs at http://localhost:8000/docs)"
wait
