#!/bin/bash
# Monitor + auto-restart Redis, arq worker, and API server
# Usage: bash scripts/watch-mq.sh [start|stop|status]

PID_DIR=/tmp/videoforge-pids
mkdir -p $PID_DIR

start_redis() {
  if ! /home/rashid/projects/videoforge/.redis-build/bin/redis-cli -p 16379 ping &>/dev/null; then
    echo "[redis] starting..."
    mkdir -p /home/rashid/projects/videoforge/.redis-build/data
    /home/rashid/projects/videoforge/.redis-build/bin/redis-server \
      --port 16379 \
      --dir /home/rashid/projects/videoforge/.redis-build/data \
      --daemonize yes
    sleep 1
    echo "[redis] started"
  else
    echo "[redis] already running"
  fi
}

start_worker() {
  if [ -f $PID_DIR/worker.pid ] && kill -0 $(cat $PID_DIR/worker.pid) 2>/dev/null; then
    echo "[worker] already running (pid $(cat $PID_DIR/worker.pid))"
  else
    echo "[worker] starting..."
    cd /home/rashid/projects/videoforge
    VIDEOFORGE_REDIS_URL=redis://localhost:16379 nohup uv run arq videoforge.worker.WorkerSettings > /tmp/arq-worker.log 2>&1 &
    echo $! > $PID_DIR/worker.pid
    echo "[worker] started (pid $!)"
  fi
}

start_api() {
  if [ -f $PID_DIR/api.pid ] && kill -0 $(cat $PID_DIR/api.pid) 2>/dev/null; then
    echo "[api] already running (pid $(cat $PID_DIR/api.pid))"
  else
    echo "[api] starting..."
    PORT=${1:-8099}
    cd /home/rashid/projects/videoforge
    VIDEOFORGE_REDIS_URL=redis://localhost:16379 nohup uv run uvicorn --factory videoforge.api.app:create_app --port $PORT --host 0.0.0.0 > /tmp/api-server.log 2>&1 &
    echo $! > $PID_DIR/api.pid
    echo "[api] started (pid $!) on port $PORT"
  fi
}

case "${1:-start}" in
  start)
    start_redis
    start_worker
    start_api "${2:-8099}"
    echo "---"
    echo "redis:   $(/home/rashid/projects/videoforge/.redis-build/bin/redis-cli -p 16379 ping 2>/dev/null || echo dead)"
    echo "worker:  $(kill -0 $(cat $PID_DIR/worker.pid 2>/dev/null) 2>/dev/null && echo ok || echo dead)"
    echo "api:     $(curl -s http://localhost:${2:-8099}/health 2>/dev/null || echo dead)"
    ;;
  stop)
    for p in worker api redis; do
      [ -f $PID_DIR/$p.pid ] && kill $(cat $PID_DIR/$p.pid) 2>/dev/null && echo "[$p] stopped" || echo "[$p] not running"
    done
    ;;
  status)
    echo "redis:   $(/home/rashid/projects/videoforge/.redis-build/bin/redis-cli -p 16379 ping 2>/dev/null || echo dead)"
    echo "worker:  $(kill -0 $(cat $PID_DIR/worker.pid 2>/dev/null) 2>/dev/null && echo ok || echo dead)"
    echo "api:     $(curl -s http://localhost:${2:-8099}/health 2>/dev/null || echo dead)"
    echo "redis keys: $(/home/rashid/projects/videoforge/.redis-build/bin/redis-cli -p 16379 DBSIZE 2>/dev/null)"
    echo "sqlite:  $(ls -lh /home/rashid/projects/videoforge/videoforge.db 2>/dev/null || echo no db)"
    ;;
esac
