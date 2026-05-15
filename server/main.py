"""
AI-gaokao 高考志愿咨询系统 - FastAPI 主应用

架构：用户提问 → 问题路由 → 向量检索 + 直接文件匹配 → SQLite分数分析 → LLM生成回答
"""
import os
import secrets
import hashlib
import time
import asyncio
import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Header
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .config import load_config, merge_runtime_config, AppConfig, load_runtime_config
from .models import ChatRequest, ChatResponse, StatusResponse, ConfigUpdate
from .router import QuestionRouter
from .retriever import KnowledgeRetriever
from .score_engine import ScoreEngine
from .llm_client import LLMClient
from .knowledge_index import KnowledgeIndex

# 全局状态
ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"
active_requests = 0
config: AppConfig = load_config()

# Admin 认证：令牌存储（token -> expires_at）
_admin_tokens: dict[str, float] = {}

# 延迟初始化的组件
router_engine: QuestionRouter = None
knowledge_index: KnowledgeIndex = None
retriever: KnowledgeRetriever = None
score_engine: ScoreEngine = None
llm_client: LLMClient = None

app = FastAPI(title="AI-gaokao", version="1.0.0")


def _get_admin_password() -> str:
    """读取管理员密码：环境变量 > 运行时配置 > 默认值"""
    env_pw = os.getenv("ADMIN_PASSWORD", "")
    if env_pw:
        return env_pw
    runtime = load_runtime_config()
    return runtime.get("adminPassword") or "admin123"


def _verify_admin_token(token: str) -> bool:
    """验证管理员令牌是否有效"""
    if not token or token not in _admin_tokens:
        return False
    if time.time() > _admin_tokens[token]:
        del _admin_tokens[token]
        return False
    return True


def _clean_expired_tokens():
    """清理过期令牌"""
    now = time.time()
    expired = [t for t, exp in _admin_tokens.items() if now > exp]
    for t in expired:
        del _admin_tokens[t]


def get_components():
    global router_engine, knowledge_index, retriever, score_engine, llm_client
    if knowledge_index is None:
        knowledge_index = KnowledgeIndex(config)
    if router_engine is None:
        router_engine = QuestionRouter(config)
    if retriever is None:
        retriever = KnowledgeRetriever(config, knowledge_index)
    if score_engine is None:
        score_engine = ScoreEngine(config)
    if llm_client is None:
        llm_client = LLMClient(config)
    return router_engine, knowledge_index, retriever, score_engine, llm_client


def extract_entities(prompt: str) -> tuple[list[str], list[str], list[str]]:
    _, ki, _, _, _ = get_components()
    return (
        ki.extract_school_names(prompt),
        ki.extract_major_names(prompt),
        ki.extract_province_names(prompt),
    )


async def answer_question(prompt: str) -> dict:
    global config
    router, ki, ret, se, llm = get_components()
    config = load_config()  # 每次请求重新读取配置

    school_names, major_names, province_names = extract_entities(prompt)
    route_result = router.classify(prompt, school_names, major_names, province_names)

    # 分数分析
    province = province_names[0] if province_names else ""
    school = school_names[0] if school_names else ""
    major = major_names[0] if major_names else ""
    score_inference = se.analyze(prompt, province, school, major, route_result["route"])

    # 知识检索
    hits = score_inference.get("hits", []) + await ret.retrieve(prompt, route_result)

    # LLM 生成答案
    answer = await llm.chat(prompt, route_result["route"], hits, score_inference.get("context", ""))

    # 去重来源
    sources = []
    seen = set()
    for h in hits:
        label = h.get("title") or h.get("path") or ""
        key = str(label).replace("\\", "/").lower()
        if key and key not in seen:
            seen.add(key)
            sources.append(label)

    return {
        "answer": answer,
        "route": route_result["route"],
        "sources": sources[:6],
        "scoreInference": score_inference.get("meta"),
    }


# --- API 路由 ---

@app.post("/api/auth/login")
async def auth_login(body: dict):
    """管理员登录，返回临时令牌"""
    password = (body.get("password") or "").strip()
    expected = _get_admin_password()
    if not password or password != expected:
        return JSONResponse({"ok": False, "error": "密码错误"}, status_code=401)

    _clean_expired_tokens()
    # 生成令牌，有效期 12 小时
    token = secrets.token_urlsafe(32)
    _admin_tokens[token] = time.time() + 43200
    return JSONResponse({"ok": True, "token": token})


@app.post("/api/auth/check")
async def auth_check(authorization: str = Header(default="")):
    """检查令牌是否有效"""
    token = authorization.replace("Bearer ", "").strip() if authorization else ""
    if _verify_admin_token(token):
        return JSONResponse({"ok": True})
    return JSONResponse({"ok": False}, status_code=401)


@app.post("/api/auth/logout")
async def auth_logout(authorization: str = Header(default="")):
    """注销登录"""
    token = authorization.replace("Bearer ", "").strip() if authorization else ""
    _admin_tokens.pop(token, None)
    return JSONResponse({"ok": True})


def _require_admin(authorization: str = Header(default="")) -> bool:
    """要求管理员权限，否则抛出 401"""
    token = authorization.replace("Bearer ", "").strip() if authorization else ""
    if not _verify_admin_token(token):
        raise HTTPException(status_code=401, detail={"error": "unauthorized"})
    return True


@app.get("/api/config")
async def get_config():
    cfg = load_config()
    return JSONResponse({
        "provider": cfg.llm_provider,
        "baseUrl": cfg.llm_base_url,
        "workspaceSlug": cfg.llm_model,
        "apiKey": cfg.llm_api_key,
        "maxConcurrency": cfg.max_concurrency,
        "qdrantUrl": cfg.qdrant_url,
        "embeddingsUrl": cfg.embedding_url,
        "embeddingModel": cfg.embedding_model,
        "topKPerCollection": cfg.top_k_per_collection,
        "systemPrompt": cfg.system_prompt,
    })


@app.post("/api/config")
async def update_config(update: dict, authorization: str = Header(default="")):
    _require_admin(authorization)
    global config
    config = merge_runtime_config(config, update)
    return JSONResponse({"ok": True})


@app.get("/api/status")
async def get_status():
    return JSONResponse({
        "activeRequests": active_requests,
        "maxConcurrency": config.max_concurrency,
    })


@app.post("/api/chat")
async def chat(req: ChatRequest):
    global active_requests
    if active_requests >= config.max_concurrency:
        raise HTTPException(status_code=429, detail={
            "error": "concurrency_limit",
            "activeRequests": active_requests,
            "maxConcurrency": config.max_concurrency,
        })

    active_requests += 1
    try:
        result = await answer_question(req.prompt)
        return JSONResponse(result)
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})
    finally:
        active_requests = max(0, active_requests - 1)


# --- 静态文件（SPA 模式）---

@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


# API 路由已在上方定义，所有 /api/* 请求不会被此捕获
# 其他所有路径回退到 index.html（SPA 路由由前端 React Router 处理）
@app.get("/{filename:path}")
async def static_files(filename: str):
    fp = STATIC_DIR / filename
    # 优先服务真实文件（assets 等）
    if fp.exists() and fp.is_file():
        return FileResponse(fp)
    # SPA fallback：所有非文件路径返回 index.html
    return FileResponse(STATIC_DIR / "index.html")


# --- 启动入口 ---

def main():
    import uvicorn
    cfg = load_config()
    uvicorn.run(
        "server.main:app",
        host=cfg.host,
        port=cfg.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
