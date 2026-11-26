#!/usr/bin/env bash
set -e

# Resolve script directory
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"

echo "=========================================="
echo " Starting ARTEMIS Attack Simulator"
echo "=========================================="

# 0. Clean up any existing instances on ports 8888, 5000, 5173
echo "Checking and cleaning previous processes..."
kill -9 $(pgrep -f "bank.py|app.py|vite") 2>/dev/null || true
sleep 1

# 0.1 Load GROQ_API_KEY from .env if present
if [ -f "$DIR/.env" ]; then
    echo "Loaded environment variables from $DIR/.env"
    set -a
    source "$DIR/.env"
    set +a
fi

# 1. Backend virtual environment setup
mkdir -p "$DIR/.tmp"
export TMPDIR="$DIR/.tmp"

if [ ! -d "$DIR/venv" ]; then
    echo "Creating Python virtual environment in $DIR/venv..."
    python3 -m venv "$DIR/venv"
    echo "Installing backend dependencies..."
    "$DIR/venv/bin/pip" install --upgrade pip
    "$DIR/venv/bin/pip" install -r "$DIR/backend/requirements.txt"
fi

# 2. Frontend dependencies
if [ ! -d "$DIR/frontend/node_modules" ]; then
    echo "Installing frontend dependencies..."
    (cd "$DIR/frontend" && npm install)
fi

# 3. Optional Sandbox (Docker)
if command -v docker &> /dev/null && docker info &> /dev/null; then
    echo "Docker is available. Starting sandbox container (optional)..."
    (cd "$DIR/sandbox" && docker compose up -d 2>/dev/null || docker-compose up -d 2>/dev/null || true)
else
    echo "Note: Docker is not running or not accessible without sudo. Backend will run in simulation mode."
fi

# 4. Start services
echo "Starting SecureBank Vulnerable Target (http://localhost:8888)..."
"$DIR/venv/bin/python" "$DIR/securebank/bank.py" &
TARGET_PID=$!

echo "Starting Flask Backend (http://localhost:5000)..."
"$DIR/venv/bin/python" "$DIR/backend/app.py" &
BACKEND_PID=$!

echo "Starting React Frontend (http://localhost:5173)..."
(cd "$DIR/frontend" && npm run dev) &
FRONTEND_PID=$!

cleanup() {
    echo ""
    echo "Stopping all ARTEMIS services..."
    kill $TARGET_PID 2>/dev/null || true
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "=========================================="
echo " ARTEMIS is running!"
echo " Target Web App: http://localhost:8888"
echo " Backend API:    http://localhost:5000"
echo " Frontend UI:    http://localhost:5173"
echo " Press Ctrl+C to stop all services"
echo "=========================================="

wait

