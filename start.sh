#!/bin/bash
# 梦幻西游藏宝阁 - 自动还价与抽签系统 启动脚本
set -e

echo "=============================================="
echo "  梦幻西游藏宝阁 - 自动还价与抽签系统"
echo "  MHXY-CBG Auto Bargain & Lottery System"
echo "=============================================="
echo ""

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 Python3，请安装 Python 3.11+"
    exit 1
fi

# 检查Node.js
if ! command -v node &> /dev/null; then
    echo "错误: 未找到 Node.js，请安装 Node.js 20+"
    exit 1
fi

echo "[1/4] 安装后端依赖..."
cd backend
pip install -r requirements.txt -q

echo "[2/4] 启动后端服务..."
cd "$SCRIPT_DIR/backend"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo "  后端服务已启动 (PID: $BACKEND_PID) - http://localhost:8000"
echo "  API文档: http://localhost:8000/docs"

echo "[3/4] 安装前端依赖..."
cd "$SCRIPT_DIR/frontend"
npm install --silent

echo "[4/4] 启动前端服务..."
npm run dev -- --host 0.0.0.0 &
FRONTEND_PID=$!
echo "  前端服务已启动 (PID: $FRONTEND_PID) - http://localhost:3000"

echo ""
echo "=============================================="
echo "  系统启动完成!"
echo "  前端: http://localhost:3000"
echo "  后端: http://localhost:8000"
echo "  API文档: http://localhost:8000/docs"
echo "=============================================="
echo ""
echo "按 Ctrl+C 停止所有服务"

# 捕获退出信号
cleanup() {
    echo ""
    echo "正在停止服务..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "服务已停止"
    exit 0
}

trap cleanup SIGINT SIGTERM

wait