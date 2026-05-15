#!/bin/bash
# AI-gaokao 高考志愿咨询系统 - Linux 启动脚本
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "========================================"
echo "  AI-gaokao 高考志愿咨询系统"
echo "  Linux 服务端启动脚本"
echo "========================================"

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] 未找到 python3，请先安装 Python 3.10+"
    exit 1
fi

# 检查并创建虚拟环境
if [ ! -d "venv" ]; then
    echo "[INFO] 创建 Python 虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
echo "[INFO] 安装 Python 依赖..."
pip install -r requirements.txt -q

# 读取 .env 文件（如果存在）
if [ -f ".env" ]; then
    echo "[INFO] 加载 .env 环境变量..."
    set -a
    source .env
    set +a
fi

# 检查知识库路径
if [ -z "$KNOWLEDGE_ROOT" ]; then
    # 默认使用项目父目录的"高考仓库"
    KNOWLEDGE_ROOT="$SCRIPT_DIR/../高考仓库"
fi

if [ ! -d "$KNOWLEDGE_ROOT" ]; then
    echo "[WARN] 知识库目录不存在: $KNOWLEDGE_ROOT"
    echo "[WARN] 请设置 KNOWLEDGE_ROOT 环境变量或创建符号链接"
    echo "[WARN] 例如: ln -s /path/to/高考仓库 $SCRIPT_DIR/knowledge"
    echo ""
    # 尝试 knowledge 符号链接
    if [ -d "$SCRIPT_DIR/knowledge" ]; then
        KNOWLEDGE_ROOT="$SCRIPT_DIR/knowledge"
        echo "[INFO] 使用符号链接: $KNOWLEDGE_ROOT"
    fi
fi

export KNOWLEDGE_ROOT

echo ""
echo "[INFO] 配置信息:"
echo "  知识库路径: $KNOWLEDGE_ROOT"
echo "  Qdrant URL: ${QDRANT_URL:-http://127.0.0.1:6333}"
echo "  Embedding URL: ${EMBEDDING_URL:-http://127.0.0.1:1234/v1/embeddings}"
echo "  LLM Provider: ${LLM_PROVIDER:-openai-compatible}"
echo "  监听端口: ${PORT:-8080}"
echo ""

# 启动服务
echo "[INFO] 启动 FastAPI 服务..."
python -m server.main

# 如果使用 uvicorn 直接启动，取消下面注释：
# uvicorn server.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8080} --workers 4
