from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx


@dataclass
class ChatRequest:
    model: str
    system_prompt: str
    user_prompt: str
    temperature: float = 0.7
    max_tokens: int = 2000


class LLMClient:
    @staticmethod
    def _build_chat_completions_url(base_url: str) -> str:
        base = base_url.strip().rstrip("/")
        if not base.startswith("http://") and not base.startswith("https://"):
            raise RuntimeError(f"无效 base_url: {base_url}")

        parsed = urlparse(base)
        path = parsed.path.rstrip("/")

        if path.endswith("/chat/completions"):
            return base
        if path.endswith("/v1"):
            return f"{base}/chat/completions"
        if path in ("", "/"):
            return f"{base}/v1/chat/completions"
        return f"{base}/chat/completions"

    async def chat(self, base_url: str, api_key: str, req: ChatRequest) -> str:
        url = self._build_chat_completions_url(base_url)

        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Novel-AI-Generator/0.1",
        }
        if api_key.strip():
            headers["Authorization"] = f"Bearer {api_key.strip()}"

        payload: dict[str, Any] = {
            "model": req.model,
            "messages": [
                {"role": "system", "content": req.system_prompt},
                {"role": "user", "content": req.user_prompt},
            ],
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
        }

        timeout = httpx.Timeout(timeout=90.0, connect=20.0, read=90.0, write=30.0)
        try:
            async with httpx.AsyncClient(timeout=timeout, http2=False) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"请求超时: {exc}") from exc
        except httpx.RequestError as exc:
            raise RuntimeError(f"网络错误: {exc}") from exc

        if response.status_code >= 400:
            body_preview = response.text[:300]
            content_type = (response.headers.get("content-type") or "").lower()
            lowered = body_preview.lower()
            if "text/html" in content_type or "<html" in lowered or "just a moment" in lowered:
                raise RuntimeError(
                    "LLM 返回了网页而不是 API JSON。请确认 base_url 是 OpenAI 兼容接口地址，"
                    "例如 `https://api.openai.com/v1` 或供应商给你的 `/v1`(或 `/api/v1`) 地址。"
                )
            raise RuntimeError(f"LLM HTTP {response.status_code}: {body_preview}")

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("LLM 返回缺少 choices")

        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()

        if isinstance(content, list):
            text_parts = [item.get("text", "") for item in content if isinstance(item, dict)]
            merged = "".join(text_parts).strip()
            if merged:
                return merged

        raise RuntimeError("LLM 返回内容为空")
