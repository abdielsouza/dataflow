set shell := ["bash", "cu"]

backend_dir := "apps/api"
frontend_dir := "apps/web"

backend:
  cd {{backend_dir}} && uv run uvicorn dataflow_api.main:app --reload --host 0.0.0.0 --port 8000

frontend:
  cd {{frontend_dir}} && bun run dev -- --host 0.0.0.0

install-backend:
  cd {{backend_dir}} && uv sync

install-frontend:
  cd {{frontend_dir}} && bun install

install: install-backend install-frontend

dev:
  #!/usr/bin/env bash
  set -m

  cd {{backend_dir}}
  uv run uvicorn dataflow_api.main:app --reload --host 0.0.0.0 --port 8000 &
  BACKEND_PID=$!

  cd ../../{{frontend_dir}}
  bun run dev -- --host 0.0.0.0 &
  FRONTEND_PID=$!

  cleanup() {
    kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
    wait "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  }

  trap cleanup EXIT INT TERM
  wait
