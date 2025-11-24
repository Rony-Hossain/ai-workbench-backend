from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    llm_ollama_base_url: str = "http://llm-ollama:11434"

    openai_api_key: str | None = None
    openai_default_model: str = "gpt-4.1-mini"

    anthropic_api_key: str | None = None
    anthropic_default_model: str = "claude-3-5-sonnet"

    xai_api_key: str | None = None
    xai_default_model: str = "grok-2"

    gemini_api_key: str | None = None
    gemini_default_model: str = "gemini-2.0-pro"

settings = Settings()
