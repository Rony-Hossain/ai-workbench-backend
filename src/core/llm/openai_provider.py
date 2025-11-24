# core/llm/openai_provider.py
import httpx
from typing import List, Any
from .base import LLMProvider, LLMMessage
from config.settings import settings

class OpenAIProvider(LLMProvider):
    def __init__(self, model: str | None = None):
        self.model = model or settings.openai_default_model
        self.api_key = settings.openai_api_key

    async def chat(self, messages: List[LLMMessage], **kwargs: Any) -> str:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY not configured")

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
