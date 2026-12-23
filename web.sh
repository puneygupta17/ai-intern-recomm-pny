#!/usr/bin/env bash
# Start or stop the whole local web app: PostgreSQL, backend (:8000) and frontend (:5173).
# Usage: bash web.sh start | bash web.sh stop
set -u

ROOT="$(cd "$(dirname "$0")" && pwd)"
RUN="$ROOT/reports/run"   # process ids and logs; reports/ is gitignored

running() { [ -f "$RUN/$1.pid" ] && kill -0 -- "-$(cat "$RUN/$1.pid")" 2>/dev/null; }

start() {
  mkdir -p "$RUN"
  brew services start postgresql@15
  set -m   # give each server its own process group, so stop also ends its child processes

  if running backend; then
    echo "Backend is already running."
  else
    (cd "$ROOT/backend" && HF_HUB_OFFLINE=1 exec nohup "$ROOT/.venv/bin/python" -m uvicorn app.main:app --reload) \
      >"$RUN/backend.log" 2>&1 </dev/null &
    echo $! >"$RUN/backend.pid"
  fi

  if running frontend; then
    echo "Frontend is already running."
  else
    (cd "$ROOT/frontend" && exec nohup npm run dev -- --strictPort) >"$RUN/frontend.log" 2>&1 </dev/null &
    echo $! >"$RUN/frontend.pid"
  fi

  echo "Waiting for the servers (up to 90 seconds)..."
  for _ in $(seq 90); do
    if ! running backend || ! running frontend; then break; fi   # a server crashed
    if curl -sf -m 2 -o /dev/null http://localhost:8000/docs && curl -sf -m 2 -o /dev/null http://localhost:5173; then
      echo "Running: http://localhost:5173"
      open http://localhost:5173
      return 0
    fi
    sleep 1
  done
  echo "Not ready. Check $RUN/backend.log and $RUN/frontend.log"
  return 1
}

stop() {
  for name in backend frontend; do
    if running "$name"; then
      kill -- "-$(cat "$RUN/$name.pid")"
      echo "Stopped $name."
    fi
    rm -f "$RUN/$name.pid"
  done
  brew services stop postgresql@15
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  *) echo "Usage: bash web.sh start|stop"; exit 1 ;;
esac
