#!/bin/bash
set -e

echo "=== Multi-Agent Chat (Local Mode) ==="
echo ""

# Ensure claude CLI is in PATH
export PATH="$HOME/.local/bin:$PATH"

# Check if meridian is installed
if ! command -v meridian &> /dev/null; then
    echo "Installing meridian (opencode-claude-max-proxy)..."
    npm install -g opencode-claude-max-proxy
fi

# Check Claude auth
echo "Checking Claude authentication..."
if ! claude auth status 2>&1 | grep -q '"loggedIn": true'; then
    echo "Error: Not logged in to Claude. Run: claude login"
    exit 1
fi
echo "Claude auth OK!"

# Install Python deps if needed
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt

# Kill any existing processes on our ports
kill $(lsof -ti:3456) 2>/dev/null || true
kill $(lsof -ti:8000) 2>/dev/null || true
sleep 1

# Start meridian in background
echo "Starting Meridian proxy on port 3456..."
meridian &
MERIDIAN_PID=$!

# Wait for proxy to be healthy
echo "Waiting for proxy..."
for i in {1..30}; do
    if curl -s http://localhost:3456/health 2>/dev/null | grep -q '"status":"healthy"'; then
        echo "Meridian proxy is healthy!"
        break
    fi
    sleep 1
done

# Start the chat app (local proxy URL)
echo "Starting chat app on port 8000..."
AGENTS_CONFIG=agents.yaml uvicorn app.main:app --host 0.0.0.0 --port 8000 &
APP_PID=$!

sleep 2
echo ""
echo "=== Ready! ==="
echo "Chat UI:          http://localhost:8000"
echo "Meridian proxy:   http://localhost:3456"
echo ""
echo "Press Ctrl+C to stop everything"

trap "echo 'Shutting down...'; kill $APP_PID $MERIDIAN_PID 2>/dev/null; exit 0" INT TERM
wait
