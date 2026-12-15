#!/usr/bin/env bash
set -euo pipefail

APP_PORT="${PORT:-10000}"
HTTP_PID=""
BOT_PID=""
ENGINE_PID=""

cleanup() {
  echo "Shutting down Look Out processes..."
  for pid in "$HTTP_PID" "$BOT_PID" "$ENGINE_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}

trap cleanup SIGINT SIGTERM EXIT

start_http() {
  echo "Starting health check server on port $APP_PORT..."
  python -m http.server "$APP_PORT" >/dev/null 2>&1 &
  HTTP_PID=$!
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

start_http
start_bot
start_engine

while true; do
  if [ -n "$HTTP_PID" ] && ! kill -0 "$HTTP_PID" 2>/dev/null; then
    echo "Health server exited; restarting..."
    start_http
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