#!/usr/bin/env bash
set -euo pipefail

APP_PORT="${PORT:-10000}"
API_PID=""
BOT_PID=""
ENGINE_PID=""

cleanup() {
  echo "Shutting down Look Out processes..."
  for pid in "$API_PID" "$BOT_PID" "$ENGINE_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}

trap cleanup SIGINT SIGTERM EXIT

start_api() {
  echo "Starting Look Out FastAPI server on port $APP_PORT..."
  uvicorn api:app --host 0.0.0.0 --port "$APP_PORT" &
  API_PID=$!
}

start_bot() {
  echo "Starting Look Out Telegram Receptionist..."
  python Bot.py &
  BOT_PID=$!
}

start_engine() {
  echo "Starting Look Out Background Engine..."
  python main.py &
  ENGINE_PID=$!
}

start_api
start_bot
start_engine

while true; do
  if [ -n "$API_PID" ] && ! kill -0 "$API_PID" 2>/dev/null; then
    echo "FastAPI server exited; restarting in 3s..."
    sleep 3
    start_api
  fi

  if [ -n "$BOT_PID" ] && ! kill -0 "$BOT_PID" 2>/dev/null; then
    echo "Bot.py exited; restarting in 3s..."
    sleep 3
    start_bot
  fi

  if [ -n "$ENGINE_PID" ] && ! kill -0 "$ENGINE_PID" 2>/dev/null; then
    echo "main.py exited; restarting in 3s..."
    sleep 3
    start_engine
  fi

  sleep 5
done