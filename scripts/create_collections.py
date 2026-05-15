#!/usr/bin/env python3
"""在 Qdrant 中创建向量集合（collection）"""
import json
import sys
import httpx
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
CONFIG_PATH = PROJECT_DIR / "config" / "collections.json"
QDRANT_URL = "http://127.0.0.1:6333"
VECTOR_SIZE = 2560


async def main():
    if not CONFIG_PATH.exists():
        print(f"[ERROR] 配置文件不存在: {CONFIG_PATH}")
        sys.exit(1)

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    async with httpx.AsyncClient(timeout=30.0) as client:
        for item in cfg["collections"]:
            name = item["name"]
            body = {
                "vectors": {
                    "size": VECTOR_SIZE,
                    "distance": item.get("recommendedDistance", "Cosine")
                }
            }
            resp = await client.put(f"{QDRANT_URL}/collections/{name}", json=body)
            status = "OK" if resp.status_code == 200 else f"ERR {resp.status_code}"
            print(f"  {name}: {status}")
    print("\n[OK] 集合创建完成")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
