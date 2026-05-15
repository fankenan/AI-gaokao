"""配置管理 - 环境变量 + 运行时配置"""
import os
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"
RUNTIME_CONFIG_PATH = DATA_DIR / "runtime_config.json"

DEFAULT_SYSTEM_PROMPT = """你是一个张雪峰风格的高考志愿填报分析助手，不要输出markdown格式的回答，直接输出纯文本，这样更像人。
回答时优先使用我提供的检索片段。
如果检索片段不足，可以结合通用经验继续分析，但必须自然说明这部分属于经验判断。
不允许编造分数、位次、投档线、专业组、就业率、保研率、排名、学科评估。
如果问题涉及历史录取数据，要提醒用户历史数据仅供参考，最终要以阳光高考、各省教育考试院、学校本科招生网为准。
回答要像一个懂高考志愿、愿意讲真话的人，先给结论，再讲原因、风险和替代方案。
回答尽量自然，不要写成表格汇报。
去除AI感觉，让人感觉他真的在和张雪峰对话。
回答风格和模板优先参考 05_张雪峰风格库 与 06_案例库，但事实判断必须服从检索到的数据。"""

HARD_STYLE_RULES = """额外硬性要求：
1. 不管什么问题，都必须带有张雪峰式表达框架：先说结论，再说现实，再说风险，再给选择。
2. 不要端着，不要百科腔，不要空泛安慰。
3. 如果数据库里有 05_张雪峰风格库 或 06_案例库 的相关片段，优先吸收它们的表达方式。
4. 风格可以直接，但事实必须贴着数据走；没有数据时要明确提醒用户自行查询官方信息。
5. 涉及录取可能性判断时，位次优先于分数；如果用户只给分数没有位次，要明确提醒：这轮只能粗判断，真正想判断得更准，需要补充位次。"""


@dataclass
class AppConfig:
    host: str = "0.0.0.0"
    port: int = 8080
    knowledge_root: str = ""
    score_db_path: str = ""
    llm_provider: str = "openai-compatible"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o"
    llm_api_key: str = ""
    embedding_url: str = "http://127.0.0.1:1234/v1/embeddings"
    embedding_model: str = "text-embedding-qwen3-embedding-4b"
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: str = ""
    top_k_per_collection: int = 3
    max_concurrency: int = 5
    system_prompt: str = DEFAULT_SYSTEM_PROMPT

    @property
    def full_system_prompt(self) -> str:
        return f"{self.system_prompt}\n\n{HARD_STYLE_RULES}"

    @property
    def knowledge_root_path(self) -> Path:
        return Path(self.knowledge_root) if self.knowledge_root else ROOT_DIR.parent / "高考仓库"


def load_runtime_config() -> dict:
    if RUNTIME_CONFIG_PATH.exists():
        try:
            return json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_runtime_config(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RUNTIME_CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_config() -> AppConfig:
    runtime = load_runtime_config()

    return AppConfig(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8080")),
        knowledge_root=os.getenv("KNOWLEDGE_ROOT", ""),
        score_db_path=os.getenv("SCORE_DB_PATH", ""),
        llm_provider=runtime.get("provider") or os.getenv("LLM_PROVIDER", "openai-compatible"),
        llm_base_url=runtime.get("baseUrl") or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_model=runtime.get("workspaceSlug") or os.getenv("LLM_MODEL", "gpt-4o"),
        llm_api_key=runtime.get("apiKey") or os.getenv("LLM_API_KEY", ""),
        embedding_url=runtime.get("embeddingsUrl") or os.getenv("EMBEDDING_URL", "http://127.0.0.1:1234/v1/embeddings"),
        embedding_model=runtime.get("embeddingModel") or os.getenv("EMBEDDING_MODEL", "text-embedding-qwen3-embedding-4b"),
        qdrant_url=runtime.get("qdrantUrl") or os.getenv("QDRANT_URL", "http://127.0.0.1:6333"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY", ""),
        top_k_per_collection=int(runtime.get("topKPerCollection") or os.getenv("TOP_K_PER_COLLECTION", "3")),
        max_concurrency=int(runtime.get("maxConcurrency") or os.getenv("MAX_CONCURRENCY", "5")),
        system_prompt=runtime.get("systemPrompt") or DEFAULT_SYSTEM_PROMPT,
    )


def merge_runtime_config(config: AppConfig, update: dict) -> AppConfig:
    current = load_runtime_config()
    for key in ["provider", "baseUrl", "workspaceSlug", "apiKey", "maxConcurrency",
                "qdrantUrl", "embeddingsUrl", "embeddingModel", "topKPerCollection", "systemPrompt",
                "adminPassword"]:
        if key in update and update[key] is not None:
            current[key] = update[key]
    save_runtime_config(current)
    return load_config()
