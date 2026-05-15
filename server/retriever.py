"""知识检索模块 - 向量检索 + 直接匹配 + 重排序"""
import re
import httpx
from pathlib import Path
from .config import AppConfig
from .embedding import EmbeddingClient


class KnowledgeRetriever:
    def __init__(self, config: AppConfig, knowledge_index):
        self.config = config
        self.ki = knowledge_index
        self.embedding = EmbeddingClient(config)

    async def query_collection(self, collection: str, vector: list[float],
                                limit: int = 3) -> list[dict]:
        url = f"{self.config.qdrant_url.rstrip('/')}/collections/{collection}/points/query"
        headers = {"Content-Type": "application/json"}
        if self.config.qdrant_api_key:
            headers["api-key"] = self.config.qdrant_api_key
        body = {"query": vector, "limit": limit, "with_payload": True, "with_vector": False}

        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.post(url, json=body, headers=headers)
            except httpx.RequestError:
                raise RuntimeError(f"qdrant_unreachable:{self.config.qdrant_url}")
            if resp.status_code != 200:
                return []
            data = resp.json()
            points = data.get("result", {}).get("points") or data.get("result") or []
            return [self._normalize_hit(collection, p) for p in points]

    def _normalize_hit(self, collection: str, point: dict) -> dict:
        payload = point.get("payload", {})
        return {
            "collection": collection,
            "score": point.get("score", 0),
            "title": payload.get("title") or payload.get("path") or payload.get("source") or payload.get("file") or collection,
            "path": payload.get("path") or payload.get("source") or "",
            "summary": payload.get("summary") or payload.get("text") or payload.get("chunk") or "",
        }

    async def retrieve(self, prompt: str, route_result: dict) -> list[dict]:
        # 确保风格案例集合总是后备
        self._ensure_style_collection(route_result)

        all_hits = self.ki.build_direct_hits(prompt, route_result["route"])
        school_names = self.ki.extract_school_names(prompt)
        major_names = self.ki.extract_major_names(prompt)
        province_names = self.ki.extract_province_names(prompt)

        # 向量检索
        collections = route_result.get("priorityCollections", []) + route_result.get("fallbackCollections", [])
        try:
            vector = await self.embedding.create_embedding(prompt)
        except RuntimeError:
            # embedding 不可用时只用直接匹配
            return self._rerank(all_hits, route_result, school_names, prompt)

        for collection in collections:
            limit = self.config.top_k_per_collection
            route = route_result["route"]
            if route == "school_consult" and collection == "gaokao_schools" and school_names:
                limit = max(self.config.top_k_per_collection * 12, 30)
            elif route == "major_consult" and collection == "gaokao_majors" and major_names:
                limit = max(self.config.top_k_per_collection * 12, 30)
            elif route in ("policy_consult", "score_tendency") and province_names and \
                    collection in ("gaokao_policies_rules", "gaokao_province_data", "gaokao_score_rules"):
                limit = max(self.config.top_k_per_collection * 12, 30)
            elif route == "score_tendency" and collection == "gaokao_schools" and school_names:
                limit = max(self.config.top_k_per_collection * 8, 24)
            elif route == "score_tendency" and collection == "gaokao_majors" and major_names:
                limit = max(self.config.top_k_per_collection * 8, 24)

            try:
                hits = await self.query_collection(collection, vector, limit)
                all_hits.extend(hits)
            except RuntimeError:
                pass

        return self._rerank(all_hits, route_result, school_names, prompt)

    def _ensure_style_collection(self, route_result: dict) -> None:
        priority = route_result.get("priorityCollections", [])
        fallback = route_result.get("fallbackCollections", [])
        if "gaokao_style_cases" not in priority and "gaokao_style_cases" not in fallback:
            fallback.insert(0, "gaokao_style_cases")
        route_result["priorityCollections"] = priority
        route_result["fallbackCollections"] = fallback

    def _rerank(self, hits: list[dict], route_result: dict,
                school_names: list[str], prompt: str) -> list[dict]:
        route = route_result["route"]
        major_names = self.ki.extract_major_names(prompt)
        province_names = self.ki.extract_province_names(prompt)
        has_explicit_schools = len(school_names) > 0
        has_major_intent = bool(re.search(r'专业|学什么|什么方向|什么专业|转专业|就业|前景|值不值得学', prompt))
        has_score_intent = bool(re.search(r'多少分|能不能上|稳不稳|冲稳保|录取概率|位次|投档线|分数线|专业组', prompt))
        has_policy_intent = bool(re.search(r'政策|赋分|提前批|专项|特招|公费|定向|军警|志愿规则|调剂|选科', prompt))
        is_plain_school_intro = has_explicit_schools and not has_major_intent and not has_score_intent and not has_policy_intent

        # Boost scores based on relevance
        for hit in hits:
            boost = 0
            if hit["collection"] == "gaokao_schools" and self._contains_school(hit, school_names):
                boost += 5
            if hit["collection"] == "gaokao_majors" and self._contains_entity(hit, major_names):
                boost += 5
            if hit["collection"] in ("gaokao_policies_rules", "gaokao_province_data", "gaokao_score_rules") and \
                    self._contains_entity(hit, province_names):
                boost += 3
            if hit["collection"] == "gaokao_style_cases":
                boost += 0.15
            hit["score"] += boost

        # Route-specific filtering
        if route == "school_consult" and has_explicit_schools:
            hits = self._filter_school_route(hits, school_names, major_names, province_names, prompt, is_plain_school_intro)
        elif route == "major_consult":
            hits = self._filter_major_route(hits, major_names, school_names, province_names, prompt)
        elif route == "policy_consult":
            hits = self._filter_policy_route(hits, province_names, school_names, major_names, prompt)
        elif route == "score_tendency":
            hits = self._filter_score_route(hits, province_names, school_names, major_names, prompt)
        elif route == "family_emotion":
            hits = self._filter_family_route(hits, major_names)

        # Deduplicate and sort
        seen = set()
        result = []
        for hit in sorted(hits, key=lambda h: -h["score"]):
            key = f"{hit['collection']}::{hit.get('path') or hit['title']}"
            if key in seen:
                continue
            seen.add(key)
            result.append(hit)

        return result[:8 if has_explicit_schools else 10]

    def _filter_school_route(self, hits, school_names, major_names, province_names, prompt, is_plain):
        named_school = [h for h in hits if h["collection"] == "gaokao_schools" and self._contains_school(h, school_names)]
        style = [] if is_plain else [h for h in hits if h["collection"] == "gaokao_style_cases" and self._is_style_relevant(h, prompt, school_names, major_names, province_names)]
        major_hits = [h for h in hits if h["collection"] == "gaokao_majors" and self._contains_entity(h, major_names)] if major_names else []
        result = named_school + style + major_hits
        return result or [h for h in hits if h["collection"] == "gaokao_schools"]

    def _filter_major_route(self, hits, major_names, school_names, province_names, prompt):
        named_major = [h for h in hits if h["collection"] == "gaokao_majors" and self._contains_entity(h, major_names)] if major_names else [h for h in hits if h["collection"] == "gaokao_majors"]
        style = [h for h in hits if h["collection"] == "gaokao_style_cases" and self._is_style_relevant(h, prompt, school_names, major_names, province_names)]
        school_hits = [h for h in hits if h["collection"] == "gaokao_schools" and (not school_names or self._contains_school(h, school_names))] if re.search(r'哪个学校|什么学校|院校|大学推荐|学校推荐|适合哪些学校', prompt) else []
        result = named_major + style + school_hits
        return result or [h for h in hits if h["collection"] in ("gaokao_majors", "gaokao_style_cases")]

    def _filter_policy_route(self, hits, province_names, school_names, major_names, prompt):
        policy = [h for h in hits if h["collection"] == "gaokao_policies_rules" and (not province_names or self._contains_entity(h, province_names))]
        province = [h for h in hits if h["collection"] == "gaokao_province_data" and (not province_names or self._contains_entity(h, province_names))]
        style = [h for h in hits if h["collection"] == "gaokao_style_cases" and self._is_style_relevant(h, prompt, school_names, major_names, province_names)]
        result = policy + province + style
        return result or [h for h in hits if h["collection"] in ("gaokao_policies_rules", "gaokao_province_data")]

    def _filter_score_route(self, hits, province_names, school_names, major_names, prompt):
        score = [h for h in hits if h["collection"] == "gaokao_score_rules" and (not province_names or self._contains_entity(h, province_names))]
        province = [h for h in hits if h["collection"] == "gaokao_province_data" and (not province_names or self._contains_entity(h, province_names))]
        school = [h for h in hits if h["collection"] == "gaokao_schools" and self._contains_school(h, school_names)] if school_names else []
        major_hits = [h for h in hits if h["collection"] == "gaokao_majors" and self._contains_entity(h, major_names)] if major_names else []
        style = [h for h in hits if h["collection"] == "gaokao_style_cases" and self._is_style_relevant(h, prompt, school_names, major_names, province_names)]
        result = score + province + school + major_hits + style
        return result or [h for h in hits if h["collection"] in ("gaokao_score_rules", "gaokao_province_data", "gaokao_schools", "gaokao_majors")]

    def _filter_family_route(self, hits, major_names):
        style = [h for h in hits if h["collection"] == "gaokao_style_cases"]
        major_hits = [h for h in hits if h["collection"] == "gaokao_majors" and self._contains_entity(h, major_names)] if major_names else [h for h in hits if h["collection"] == "gaokao_majors"]
        return style + major_hits

    def _contains_school(self, hit: dict, names: list[str]) -> bool:
        return self._contains_entity(hit, names)

    def _contains_entity(self, hit: dict, names: list[str]) -> bool:
        if not names:
            return False
        haystack = f"{hit.get('title', '')}\n{hit.get('path', '')}\n{hit.get('summary', '')}"
        haystack = haystack.replace("(", "（").replace(")", "）")
        return any(name in haystack for name in names)

    def _is_style_relevant(self, hit: dict, prompt: str, school_names: list[str],
                           major_names: list[str], province_names: list[str]) -> bool:
        text = f"{hit.get('title', '')}\n{hit.get('path', '')}\n{hit.get('summary', '')}"
        text = text.replace("(", "（").replace(")", "）")
        if self._contains_entity(hit, school_names) or self._contains_entity(hit, major_names) or self._contains_entity(hit, province_names):
            return True
        if "北京" in province_names and "北京" in text:
            return True
        return any([
            bool(re.search(r'捡漏|低分|冷门|波动|大小年|冲稳保|可搏|保底', prompt) and re.search(r'捡漏|低分|冷门|波动|大小年|冲稳保|可搏|保底|谨慎搏', text)),
            bool(re.search(r'名字|名气|听起来|校名', prompt) and '被名字耽误' in text),
            bool(re.search(r'普通家庭|没钱|低学费|尽早赚钱|考编|考公|就业', prompt) and re.search(r'普通家庭|低学费|尽早就业|考编|考公|就业', text)),
        ])
