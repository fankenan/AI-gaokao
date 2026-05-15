#!/usr/bin/env python3
"""将 staging 目录中的 Markdown 文件向量化并导入 Qdrant"""
import hashlib
import json
import sys
import httpx
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
STAGING_ROOT = PROJECT_DIR / "data" / "staging"
QDRANT_URL = "http://127.0.0.1:6333"
EMBEDDING_URL = "http://127.0.0.1:1234/v1/embeddings"
EMBEDDING_MODEL = "text-embedding-qwen3-embedding-4b"

COLLECTION_MAP = {
    "policies_rules": "gaokao_policies_rules",
    "province_data": "gaokao_province_data",
    "schools": "gaokao_schools",
    "majors": "gaokao_majors",
    "style_cases": "gaokao_style_cases",
    "score_rules": "gaokao_score_rules",
}


def walk_md(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted([fp for fp in directory.rglob("*.md") if fp.is_file()])


def split_chunks(text: str, max_len: int = 1200) -> list[str]:
    """按标题和段落分割文本为块"""
    text = text.strip()
    # 按 ## 标题分割
    sections = [s.strip() for s in text.split("\n## ") if s.strip()]
    if not sections:
        sections = [text]

    chunks = []
    for section in sections:
        if len(section) <= max_len:
            chunks.append(section)
            continue
        paragraphs = section.split("\n\n")
        current = ""
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            if len(current) + len(para) + 2 > max_len and current:
                chunks.append(current.strip())
                current = para
            else:
                current = f"{current}\n\n{para}" if current else para
        if current.strip():
            chunks.append(current.strip())

    return [c for c in chunks if len(c) > 40]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            EMBEDDING_URL,
            json={"model": EMBEDDING_MODEL, "input": texts},
            headers={"Content-Type": "application/json"},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"embedding_failed: {resp.status_code}")
        data = resp.json()
        return [item["embedding"] for item in data["data"]]


async def upsert_points(collection: str, points: list[dict]):
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.put(
            f"{QDRANT_URL}/collections/{collection}/points?wait=true",
            json={"points": points},
            headers={"Content-Type": "application/json"},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"upsert_failed {collection}: {resp.status_code}")


async def ingest_folder(key: str):
    folder = STAGING_ROOT / key
    collection = COLLECTION_MAP.get(key)
    if not folder.exists() or not collection:
        return

    files = walk_md(folder)
    total_chunks = 0

    for fp in files:
        rel = str(fp.relative_to(folder)).replace("\\", "/")
        text = fp.read_text(encoding="utf-8")
        chunks = split_chunks(text)
        total_chunks += len(chunks)

        for i in range(0, len(chunks)):
            chunk = chunks[i]
            vectors = await embed_texts([chunk])
            h = hashlib.sha1(f"{collection}:{rel}:{i}".encode()).hexdigest()[:32]
            pid = f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"

            point = {
                "id": pid,
                "vector": vectors[0],
                "payload": {
                    "source": rel,
                    "chunk_index": i,
                    "text": chunk,
                    "category": key,
                    "collection": collection,
                },
            }
            await upsert_points(collection, [point])
            print(f"  {collection} :: {rel} :: {i + 1}/{len(chunks)}")

    print(f"[DONE] {collection} files={len(files)} chunks={total_chunks}")


async def main():
    keys = sys.argv[1:] if len(sys.argv) > 1 else list(COLLECTION_MAP.keys())
    for key in keys:
        if key in COLLECTION_MAP:
            await ingest_folder(key)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
