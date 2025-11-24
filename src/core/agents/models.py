from pydantic import BaseModel, Field
from typing import Literal, Dict, Any, Optional
from uuid import UUID, uuid4

ModelBackend = Literal["ollama", "openai", "anthropic", "xai", "gemini"]

class AgentConfig(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    role: str
    description: str = ""
    backend: ModelBackend = "ollama"
    model_name: str
    temperature: float = 0.2
    max_tokens: int = 2048
    tools: Dict[str, Any] = {}
    archived: bool = False
    permissions_profile_id: Optional[str] = None
