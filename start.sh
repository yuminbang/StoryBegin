#!/bin/bash

# Get script directory
PROJECT_ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== 墨语 Project Launcher ===${NC}"

# Function to check and kill process on port
kill_port() {
    local port=$1

    is_safe_dev_process() {
        local cmd=$1
        case "$cmd" in
            uvicorn|python|python3|node|npm|vite)
                return 0
                ;;
            *)
                return 1
                ;;
        esac
    }

    # Find PID using lsof (works on macOS/Linux)
    if command -v lsof >/dev/null; then
        local pids
        pids=$(lsof -tiTCP:$port -sTCP:LISTEN 2>/dev/null)

        if [ -z "$pids" ]; then
            return 0
        fi

        for pid in $pids; do
            local cmd
            cmd=$(ps -p "$pid" -o comm= 2>/dev/null | xargs basename)

            if is_safe_dev_process "$cmd"; then
                echo -e "${RED}Port $port is occupied by local dev process $cmd (PID $pid). Stopping it...${NC}"
                kill "$pid" 2>/dev/null
                sleep 1

                if kill -0 "$pid" 2>/dev/null; then
                    echo -e "${RED}Process $pid did not stop gracefully. Forcing termination...${NC}"
                    kill -9 "$pid" 2>/dev/null
                    sleep 1
                fi
            else
                echo -e "${RED}Port $port is occupied by $cmd (PID $pid).${NC}"
                echo -e "${RED}Refusing to kill it automatically because it may belong to Docker or another system service.${NC}"
                echo -e "${RED}Please stop the existing service manually, then rerun this script.${NC}"
                return 1
            fi
        done
    else
        echo -e "${RED}Warning: 'lsof' not found. Cannot check port $port usage.${NC}"
    fi
}

# Function to handle cleanup
cleanup() {
    echo -e "\n${BLUE}Shutting down services...${NC}"
    if [ -n "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null
    fi
    if [ -n "$FRONTEND_PID" ]; then
        kill $FRONTEND_PID 2>/dev/null
    fi
    echo -e "${GREEN}Services stopped.${NC}"
    exit
}

trap cleanup SIGINT SIGTERM

# Start Backend
echo -e "${GREEN}Starting Backend Server...${NC}"
kill_port 8000 || exit 1
cd "$PROJECT_ROOT/backend"

# Check if uvicorn is available
if ! command -v uvicorn &> /dev/null; then
    echo -e "${RED}Error: uvicorn not found.${NC}"
    echo "Please ensure you have installed python dependencies."
    echo "Try: pip install -r requirements.txt"
    exit 1
fi

# Run backend in background
uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!
echo "Backend started with PID: $BACKEND_PID"

# Start Frontend
echo -e "${GREEN}Starting Frontend Server...${NC}"
kill_port 3000 || exit 1
cd "$PROJECT_ROOT/frontend"

# Check dependencies
if [ ! -d "node_modules" ]; then
    echo -e "${BLUE}Installing frontend dependencies...${NC}"
    if ! npm install; then
        echo -e "${RED}Failed to install frontend dependencies.${NC}"
        cleanup
    fi
fi

# Run frontend in background
npm run dev &
FRONTEND_PID=$!
echo "Frontend started with PID: $FRONTEND_PID"

echo -e "${BLUE}=======================================${NC}"
echo -e "Project is running!"
echo -e "Frontend: http://localhost:3000"
echo -e "Backend:  http://localhost:8000"
echo -e "API Docs: http://localhost:8000/docs"
echo -e "${BLUE}Press Ctrl+C to stop all services.${NC}"
echo -e "${BLUE}=======================================${NC}"

# Wait for processes
wait
