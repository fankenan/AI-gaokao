# AI-gaokao 高考志愿咨询系统

基于"本地知识库 + 向量引擎(Qdrant) + 大语言模型"的开源高考志愿咨询系统，Linux 服务器部署版。

## 系统架构

```
用户提问 → 问题路由 → 向量检索 + 直接文件匹配 → SQLite分数分析 → LLM生成回答
```

### 核心模块

| 模块 | 说明 |
|------|------|
| `server/router.py` | 问题分类路由引擎（学校/专业/政策/分数/家庭情绪） |
| `server/retriever.py` | 知识检索（Qdrant 向量检索 + 实体名直接文件匹配 + 重排序） |
| `server/score_engine.py` | SQLite 历史录取数据查询与冲稳保分析 |
| `server/llm_client.py` | 多提供商 LLM 客户端（OpenAI/Anthropic/AnythingLLM） |
| `server/embedding.py` | Embedding 服务客户端 |
| `server/knowledge_index.py` | 知识库文件索引与实体名提取 |
| `server/main.py` | FastAPI 主应用 |

## 快速开始

### 1. 前置依赖

- Python 3.10+
- Qdrant 向量数据库（Docker 或本地安装）
- Embedding 服务（LM Studio 或兼容 OpenAI Embeddings API 的服务）
- LLM API Key（OpenAI / Anthropic / 其他兼容接口）

### 2. 部署步骤

```bash
# 克隆项目
git clone <repo-url>
cd AI-gaokao

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入你的配置

# 链接知识库（如果不在默认位置）
ln -s /path/to/高考仓库 ./knowledge

# 初始化录取数据库
python scripts/init_db.py

# 构建知识库 staging
python scripts/build_staging.py /path/to/高考仓库

# 创建 Qdrant 集合
python scripts/create_collections.py

# 向量化并导入知识库到 Qdrant
python scripts/ingest_data.py

# 启动服务
bash start.sh
```

### 3. Docker 部署

```bash
# 配置环境变量
cp .env.example .env

# 启动（含 Qdrant）
KNOWLEDGE_ROOT=/path/to/高考仓库 docker-compose up -d
```

### 4. 访问

- 首页：`http://<服务器IP>:8080/`
- 咨询对话：`http://<服务器IP>:8080/chat.html`
- 后台控制台：`http://<服务器IP>:8080/admin.html`

## 配置说明

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `HOST` | 监听地址 | `0.0.0.0` |
| `PORT` | 监听端口 | `8080` |
| `KNOWLEDGE_ROOT` | 知识库根目录（高考仓库路径） | 自动检测 |
| `SCORE_DB_PATH` | 录取数据库路径 | 自动检测 |
| `QDRANT_URL` | Qdrant 服务地址 | `http://127.0.0.1:6333` |
| `EMBEDDING_URL` | Embedding 服务地址 | `http://127.0.0.1:1234/v1/embeddings` |
| `EMBEDDING_MODEL` | Embedding 模型名 | `text-embedding-qwen3-embedding-4b` |
| `LLM_PROVIDER` | LLM 提供商 | `openai-compatible` |
| `LLM_BASE_URL` | LLM API Base URL | `https://api.openai.com/v1` |
| `LLM_MODEL` | LLM 模型名 | `gpt-4o` |
| `LLM_API_KEY` | LLM API Key | - |

### 运行时配置

通过后台控制台（`/admin.html`）可以实时修改以下配置，无需重启：
- LLM 接口参数（provider、base URL、model、API key）
- Qdrant 和 Embedding 服务地址
- 系统提示词
- 并发上限与 TopK

## 知识库准备

系统需要以下知识库目录结构（与原项目高考仓库相同）：

```
高考仓库/
├── 01_政策规则/    # 各省高考政策、赋分规则、提前批等
├── 02_省份数据/    # 各省录取数据总览
├── 03_院校库/      # 院校介绍与分析
├── 04_专业库/      # 专业介绍、前景分析
├── 05_张雪峰风格库/ # 表达风格、家庭约束标签
├── 06_案例库/      # 咨询案例
└── 07_录取数据/    # 历史录取数据（SQLite）+ 规则说明
```

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/chat` | POST | 提交问题，返回 AI 回答 |
| `/api/config` | GET | 获取当前配置 |
| `/api/config` | POST | 更新配置 |
| `/api/status` | GET | 获取服务状态 |

## 与原项目的关系

本版本将原 Node.js 实现完整迁移到 Python FastAPI，保留全部核心功能：

- 保留全部 5 种问题路由策略
- 保留 Qdrant 向量检索 + 实体名直接文件匹配的双通道检索
- 保留 SQLite 历史数据查分与冲稳保分析
- 保留多 LLM 提供商支持
- 新增 Docker Compose 一键部署
- 新增环境变量配置管理
- 新增运行时动态配置（无需重启）
