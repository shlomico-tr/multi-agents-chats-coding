#!/bin/bash
set -e

echo "=== Multi-Agent Chat ==="
echo ""

# Ensure claude CLI is in PATH (macOS installs it to ~/.local/bin)
export PATH="$HOME/.local/bin:$PATH"

# Check if meridian/opencode-claude-max-proxy is installed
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

# Kill any existing meridian on port 3456
kill $(lsof -ti:3456) 2>/dev/null || true
sleep 1

# Start meridian in background
echo "Starting Meridian proxy on port 3456..."
meridian &
MERIDIAN_PID=$!

# Wait for proxy to be healthy
echo "Waiting for proxy to be ready..."
for i in {1..30}; do
    HEALTH=$(curl -s http://localhost:3456/health 2>/dev/null || echo "")
    if echo "$HEALTH" | grep -q '"status":"healthy"'; then
        echo "Meridian proxy is healthy!"
        break
    fi
    if [ "$i" -eq 30 ]; then
        echo "Warning: Proxy started but health check shows: $HEALTH"
    fi
    sleep 1
done

# Start the chat app
echo "Building and starting chat app..."
docker compose up --build -d

echo ""
echo "=== Ready! ==="
echo "Chat UI:          http://localhost:5000"
echo "Meridian proxy:   http://localhost:3456"
echo "Telemetry:        http://localhost:3456/telemetry"
echo ""
echo "Press Ctrl+C to stop everything"

# Wait and cleanup on exit
trap "echo 'Shutting down...'; docker compose down; kill $MERIDIAN_PID 2>/dev/null; exit 0" INT TERM
wait
