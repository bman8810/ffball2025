#!/bin/bash
# Startup script for Feature 006 - Enhanced Waiver Wire UI
#
# Backend: http://localhost:8002
# Frontend: http://localhost:3002
# API Docs: http://localhost:8002/docs

echo "Starting Fantasy Football 2025 servers..."
echo ""

# Start backend
echo "Starting backend on port 8002..."
source .venv/bin/activate
python -m src.main &
BACKEND_PID=$!
echo "Backend PID: $BACKEND_PID"

# Wait for backend to start
sleep 3

# Test backend health
if curl -s http://localhost:8002/health > /dev/null; then
    echo "✓ Backend is running: http://localhost:8002"
    echo "  API Docs: http://localhost:8002/docs"
else
    echo "✗ Backend failed to start"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

echo ""

# Start frontend
echo "Starting frontend on port 3002..."
cd frontend
npm run dev &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"
cd ..

# Wait for frontend to start
sleep 5

# Test frontend
if curl -s http://localhost:3002 > /dev/null; then
    echo "✓ Frontend is running: http://localhost:3002"
    echo "  Waiver Wire: http://localhost:3002/waiver-wire"
else
    echo "✗ Frontend failed to start"
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit 1
fi

echo ""
echo "=========================================="
echo "All servers running successfully!"
echo "=========================================="
echo ""
echo "Backend:  http://localhost:8002"
echo "Frontend: http://localhost:3002"
echo "Waiver:   http://localhost:3002/waiver-wire"
echo ""
echo "To stop servers:"
echo "  kill $BACKEND_PID $FRONTEND_PID"
echo ""
echo "Press Ctrl+C to stop all servers..."

# Keep script running and forward signals
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM

wait
