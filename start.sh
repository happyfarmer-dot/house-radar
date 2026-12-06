#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 啟動 房市破盤雷達 (House Radar)..."

# Start FastAPI backend
(
  cd "$ROOT_DIR/backend"
  exec "$ROOT_DIR/backend/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port 8000
) &
BACKEND_PID=$!

# Start Vite frontend
(
  cd "$ROOT_DIR/frontend"
  exec npm run dev -- --host 0.0.0.0 --port 5173
) &
FRONTEND_PID=$!

cleanup() {
  echo "🛑 正在關閉前後端服務..."
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "✅ 後端 API 已啟動：http://localhost:8000 (Swagger: http://localhost:8000/docs)"
echo "✅ 前端介面已啟動：http://localhost:5173"
wait
