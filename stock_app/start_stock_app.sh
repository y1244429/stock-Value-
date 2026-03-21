#!/bin/bash
# 股票分析系统启动脚本

echo "🎯 启动股票分析系统..."
echo "======================================"

# 检查端口占用
if lsof -Pi :5002 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "⚠️  端口 5002 已被占用，正在停止..."
    lsof -ti:5002 | xargs kill -9 2>/dev/null || true
    sleep 2
fi

# 安装依赖
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv venv
fi

echo "📦 安装依赖..."
source venv/bin/activate
pip install -r requirements.txt -q

# 启动应用
echo "🚀 启动股票分析服务..."
python app.py
