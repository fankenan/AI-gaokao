"""数据模型定义"""
from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=5000)


class ChatResponse(BaseModel):
    answer: str
    route: str
    sources: list[str] = []
    score_inference: Optional[dict] = None


class ConfigUpdate(BaseModel):
    provider: Optional[str] = None
    baseUrl: Optional[str] = None
    workspaceSlug: Optional[str] = None
    apiKey: Optional[str] = None
    maxConcurrency: Optional[int] = None
    qdrantUrl: Optional[str] = None
    embeddingsUrl: Optional[str] = None
    embeddingModel: Optional[str] = None
    topKPerCollection: Optional[int] = None
    systemPrompt: Optional[str] = None


class StatusResponse(BaseModel):
    active_requests: int = 0
    max_concurrency: int = 5


class RouteResult(BaseModel):
    route: str
    reason: str
    priority_collections: list[str] = []
    fallback_collections: list[str] = []
    avoid_collections: list[str] = []


class SearchHit(BaseModel):
    collection: str
    score: float
    title: str
    path: str = ""
    summary: str = ""


class ScoreMeta(BaseModel):
    province: str = ""
    school: str = ""
    major: str = ""
    score: Optional[int] = None
    rank: Optional[int] = None
    tendency: str = ""
    db_available: bool = True
