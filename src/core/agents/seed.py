# backend/src/core/agents/seed.py
from .models import AgentConfig
from .registry import agent_registry

def seed_default_agents() -> None:
    planner = AgentConfig(
        name="Planner",
        role="planner",
        backend="ollama",
        model_name="llama3.1:8b",
        description="Breaks down goals into plans and tasks."
    )
    lead = AgentConfig(
        name="Lead Engineer",
        role="lead_engineer",
        backend="ollama",
        model_name="qwen2.5-coder:7b",
        description="Writes and refactors code."
    )
    utility = AgentConfig(
        name="Utility",
        role="utility",
        backend="ollama",
        model_name="phi3:3.8b",
        description="Fast summaries, metadata, light tasks."
    )

    for a in (planner, lead, utility):
        agent_registry.upsert(a)
