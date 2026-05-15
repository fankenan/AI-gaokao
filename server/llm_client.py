"""LLM 客户端 - 支持 OpenAI Compatible / Anthropic Compatible / AnythingLLM"""
import httpx
from .config import AppConfig


class LLMClient:
    def __init__(self, config: AppConfig):
        self.config = config

    def build_system_prompt(self) -> str:
        return self.config.full_system_prompt

    def build_user_prompt(self, prompt: str, route: str, hits: list[dict],
                          extra_context: str = "") -> str:
        context = "\n\n".join([
            "\n".join(filter(None, [
                f"来源{i+1}：{h['title']}",
                f"路径：{h['path']}" if h.get("path") else "",
                f"内容：{h['summary']}".strip(),
            ]))
            for i, h in enumerate(hits)
        ])

        parts = [
            f"问题路由：{route}",
            f"07数据简要判断：\n{extra_context}" if extra_context else "",
            "请先基于下面这些检索片段回答：",
            context or "当前没有命中片段。",
            "",
            f"用户问题：\n{prompt}",
        ]
        return "\n".join(filter(None, parts))

    async def chat(self, prompt: str, route: str, hits: list[dict],
                   extra_context: str = "") -> str:
        provider = self.config.llm_provider
        if provider == "anthropic-compatible":
            return await self._call_anthropic(prompt, route, hits, extra_context)
        elif provider == "anythingllm":
            return await self._call_anythingllm(prompt, route, hits, extra_context)
        else:
            return await self._call_openai(prompt, route, hits, extra_context)

    async def _call_openai(self, prompt: str, route: str, hits: list[dict],
                           extra_context: str = "") -> str:
        url = f"{self.config.llm_base_url.rstrip('/')}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.config.llm_api_key:
            headers["Authorization"] = f"Bearer {self.config.llm_api_key}"

        body = {
            "model": self.config.llm_model,
            "temperature": 0.45,
            "messages": [
                {"role": "system", "content": self.build_system_prompt()},
                {"role": "user", "content": self.build_user_prompt(prompt, route, hits, extra_context)},
            ],
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(url, json=body, headers=headers)
            except httpx.RequestError:
                raise RuntimeError(f"llm_unreachable:{self.config.llm_base_url}")
            if resp.status_code != 200:
                raise RuntimeError(f"llm_failed_{resp.status_code}")
            data = resp.json()
            return data.get("choices", [{}])[0].get("message", {}).get("content") or "模型没有返回内容。"

    async def _call_anthropic(self, prompt: str, route: str, hits: list[dict],
                              extra_context: str = "") -> str:
        url = f"{self.config.llm_base_url.rstrip('/')}/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.config.llm_api_key,
            "anthropic-version": "2023-06-01",
        }
        body = {
            "model": self.config.llm_model,
            "max_tokens": 2048,
            "temperature": 0.45,
            "system": self.build_system_prompt(),
            "messages": [{"role": "user", "content": self.build_user_prompt(prompt, route, hits, extra_context)}],
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(url, json=body, headers=headers)
            except httpx.RequestError:
                raise RuntimeError(f"anthropic_unreachable:{self.config.llm_base_url}")
            if resp.status_code != 200:
                raise RuntimeError(f"anthropic_failed_{resp.status_code}")
            data = resp.json()
            content = data.get("content", [])
            if isinstance(content, list):
                return "".join(c.get("text", "") for c in content if c.get("type") == "text").strip() or "模型没有返回内容。"
            return str(content) or "模型没有返回内容。"

    async def _call_anythingllm(self, prompt: str, route: str, hits: list[dict],
                                extra_context: str = "") -> str:
        url = f"{self.config.llm_base_url.rstrip('/')}/workspace/{self.config.llm_model}/chat"
        headers = {"Content-Type": "application/json"}
        if self.config.llm_api_key:
            headers["Authorization"] = f"Bearer {self.config.llm_api_key}"

        message = f"{self.build_system_prompt()}\n\n{self.build_user_prompt(prompt, route, hits, extra_context)}"
        body = {"message": message, "mode": "chat"}

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(url, json=body, headers=headers)
            except httpx.RequestError:
                raise RuntimeError(f"anythingllm_unreachable:{self.config.llm_base_url}")
            if resp.status_code != 200:
                raise RuntimeError(f"anythingllm_failed_{resp.status_code}")
            data = resp.json()
            return data.get("textResponse") or data.get("response") or data.get("message") or "模型没有返回内容。"
