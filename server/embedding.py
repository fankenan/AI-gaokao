"""Embedding 服务客户端"""
import httpx
from .config import AppConfig


class EmbeddingClient:
    def __init__(self, config: AppConfig):
        self.config = config
        self.url = config.embedding_url.rstrip("/")
        self.model = config.embedding_model

    async def create_embedding(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(
                    self.url,
                    json={"model": self.model, "input": text},
                    headers={"Content-Type": "application/json"},
                )
            except httpx.RequestError:
                raise RuntimeError(f"embeddings_unreachable:{self.url}")

            if resp.status_code != 200:
                raise RuntimeError(f"embedding_failed_{resp.status_code}")

            data = resp.json()
            vector = data.get("data", [{}])[0].get("embedding")
            if not isinstance(vector, list):
                raise RuntimeError("embedding_vector_missing")
            return vector

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                self.url,
                json={"model": self.model, "input": texts},
                headers={"Content-Type": "application/json"},
            )
            if resp.status_code != 200:
                raise RuntimeError(f"embedding_batch_failed_{resp.status_code}")
            data = resp.json()
            return [item["embedding"] for item in data.get("data", [])]
