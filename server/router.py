"""问题分类路由引擎 - 先分类再检索"""
import json
from pathlib import Path
from .config import AppConfig, CONFIG_DIR

ROUTING_RULES_PATH = CONFIG_DIR / "routing_rules.json"


def load_routing_rules() -> dict:
    if ROUTING_RULES_PATH.exists():
        return json.loads(ROUTING_RULES_PATH.read_text(encoding="utf-8"))
    return {}


class QuestionRouter:
    def __init__(self, config: AppConfig):
        self.config = config
        self.rules = load_routing_rules()
        self._routes = self.rules.get("routes", [])

    def classify(self, question: str, school_names: list[str] = None,
                 major_names: list[str] = None, province_names: list[str] = None) -> dict:
        if school_names is None:
            school_names = []
        if major_names is None:
            major_names = []
        if province_names is None:
            province_names = []

        q = question
        policy_hint = bool(_re_match_keywords(q, ["政策", "赋分", "提前批", "专项", "特招",
                                                    "公费", "定向", "军警", "志愿规则", "调剂", "选科"]))
        score_hint = bool(_re_match_keywords(q, ["多少分", "能不能上", "能不能报", "报不报得上",
                                                  "报得上", "稳不稳", "冲稳保", "录取概率", "位次",
                                                  "投档线", "分数线", "专业组", "录取"]))
        score_hint = score_hint or bool(_re_match(r'\d{3,4}分', q))

        # 分数/位次问题优先
        if score_hint and (province_names or school_names or major_names):
            route = self._find_route("score_tendency")
            if route:
                return self._make_result(route, f"explicit_score_detected:{_join_entities(province_names, school_names, major_names)}")

        # 明确学校名
        if school_names:
            route = self._find_route("school_consult")
            if route:
                return self._make_result(route, f"explicit_school:{'|'.join(school_names)}")

        # 省份 + 政策关键词
        if province_names and policy_hint:
            route = self._find_route("policy_consult")
            if route:
                return self._make_result(route, f"province_policy:{'|'.join(province_names[:3])}")

        # 省份 + 分数
        if province_names and score_hint:
            route = self._find_route("score_tendency")
            if route:
                return self._make_result(route, f"province_score:{'|'.join(province_names[:3])}")

        # 明确专业名
        if major_names:
            route = self._find_route("major_consult")
            if route:
                return self._make_result(route, f"explicit_major:{'|'.join(major_names[:3])}")

        # 关键词匹配
        ranked = []
        for route in self._routes:
            score = sum(1 for kw in route.get("trigger", []) if kw in q)
            if score > 0:
                ranked.append((route, score))
        ranked.sort(key=lambda x: -x[1])

        if ranked:
            best, score = ranked[0]
            return self._make_result(best, f"matched_{score}_keywords")

        # 默认专业咨询
        return {
            "route": "major_consult",
            "reason": "no_match_default",
            "priorityCollections": ["gaokao_majors", "gaokao_style_cases"],
            "fallbackCollections": ["gaokao_policies_rules", "gaokao_province_data"],
            "avoidCollections": ["gaokao_schools"],
        }

    def _find_route(self, route_id: str) -> dict | None:
        for r in self._routes:
            if r["id"] == route_id:
                return r
        return None

    def _make_result(self, route: dict, reason: str) -> dict:
        return {
            "route": route["id"],
            "reason": reason,
            "priorityCollections": route.get("priorityCollections", []),
            "fallbackCollections": route.get("fallbackCollections", []),
            "avoidCollections": route.get("avoidCollections", []),
        }


def _re_match(pattern: str, text: str) -> bool:
    import re
    return bool(re.search(pattern, text))


def _re_match_keywords(text: str, keywords: list[str]) -> list[str]:
    return [kw for kw in keywords if kw in text]


def _join_entities(*groups: list[str]) -> str:
    parts = []
    for g in groups:
        parts.extend(g[:2])
    return "|".join(parts)
