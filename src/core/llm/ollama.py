import httpx
from typing import List, Any
from .base import LLMProvider, LLMMessage
from config.settings import settings

class OllamaProvider(LLMProvider):
    def __init__(self, model: str = "llama3.1"):
        self.base_url = settings.llm_ollama_base_url.rstrip("/")
        self.model = model

    async def chat(self, messages: List[LLMMessage], **kwargs: Any) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(f"{self.base_url}/v1/chat/completions", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

