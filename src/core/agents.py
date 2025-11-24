# workbench/backend/src/core/agents.py
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import httpx

from core import rag, conversations
from core.conversations import Conversation, ConversationMessage
from core.graph import ExecutionContext
from core.state import get_state
from workspace.registry import WorkspaceRegistry


LLM_ENDPOINT = "http://litellm:4000/v1/chat/completions"
LLM_MODEL = "gpt-4.1-mini"


@dataclass
class AgentResult:
    conversation: Conversation
    messages: List[ConversationMessage]
    answer: str


class WorkspaceAssistantAgent:
    # unchanged from earlier version; you can keep it as “simple mode”
    def __init__(self, workspace_id: str, workspace_registry: Optional[WorkspaceRegistry] = None) -> None:
        self.workspace_id = workspace_id
        self.registry = workspace_registry or get_state().workspace_registry

    def _ensure_conversation(self, conv: Optional[Conversation]) -> Conversation:
        if conv:
            return conv
        return conversations.create_conversation(self.workspace_id)

    async def run(self, user_input: str, conv: Optional[Conversation] = None) -> AgentResult:
        conv = self._ensure_conversation(conv)
        user_msg = conversations.append_message(conv, "user", user_input)
        code_hits = rag.search_code(self.workspace_id, user_input, 6)
        chat_hits = rag.search_conversation_history(self.workspace_id, user_input, 6)
        recent = conversations.load_messages(conv.id, limit=8)

        system_prompt = (
            "You are an AI workspace assistant. Use the provided code context and past chat to answer precisely. "
            "If files or details are missing, say so explicitly."
        )

        context_str = build_context_block(code_hits, chat_hits, recent)

        messages_payload = [
            {"role": "system", "content": system_prompt},
            {"role": "system", "content": f"WORKSPACE_ID={self.workspace_id}\nCONTEXT:\n{context_str}"},
            {"role": "user", "content": user_input},
        ]

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                LLM_ENDPOINT,
                json={"model": LLM_MODEL, "messages": messages_payload, "temperature": 0.2},
            )
            resp.raise_for_status()
            data = resp.json()
            answer = data["choices"][0]["message"]["content"]

        assistant_msg = conversations.append_message(conv, "assistant", answer)

        return AgentResult(
            conversation=conv,
            messages=[user_msg, assistant_msg],
            answer=answer,
        )


def build_context_block(code_hits, chat_hits, recent) -> str:
    blocks: List[str] = []

    if code_hits:
        code_strs = []
        for hit in code_hits:
            meta = hit["metadata"]
            code_strs.append(
                f"FILE: {meta.get('path')}\n"
                f"CONTENT SNIPPET:\n{hit['document']}\n"
                "----"
            )
        blocks.append("CODE CONTEXT:\n" + "\n".join(code_strs))

    if chat_hits:
        chat_strs = []
        for hit in chat_hits:
            meta = hit["metadata"]
            chat_strs.append(
                f"[{meta.get('role')} at {meta.get('created_at')}] "
                f"(conversation {meta.get('conversation_id')} index {meta.get('index')}):\n"
                f"{hit['document']}\n"
                "----"
            )
        blocks.append("PAST CHAT CONTEXT:\n" + "\n".join(chat_strs))

    if recent:
        history_strs = [f"{m.role.upper()}: {m.content}" for m in recent]
        blocks.append("RECENT CONVERSATION:\n" + "\n".join(history_strs))

    return "\n\n".join(blocks) if blocks else "(no context)"


# ─────────────────────────────
#  Graph node step functions
# ─────────────────────────────

async def run_planner_step(ctx: ExecutionContext) -> ExecutionContext:
    """
    Planner interprets user_input and decides what operations are needed.
    For now, it always does: search + maybe edit + maybe test.
    Later, parse a simple plan JSON.
    """
    conv = ctx.conversation or conversations.create_conversation(ctx.workspace_id)
    ctx.conversation = conv

    planner_prompt = (
        "You are a planning agent for a code workspace.\n"
        "User input:\n"
        f"{ctx.user_input}\n\n"
        "Decide what needs to happen in this order among: [search_code, edit_files, run_tests]. "
        "Respond in JSON with keys: steps (array of strings) and brief_plan (string). "
        "Example:\n"
        "{\"steps\": [\"search_code\", \"edit_files\", \"run_tests\"], \"brief_plan\": \"Explain what you'll do\"}"
    )

    conversations.append_message(conv, "user", f"[PLANNER-INPUT]\n{ctx.user_input}")

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            LLM_ENDPOINT,
            json={
                "model": LLM_MODEL,
                "messages": [{"role": "system", "content": planner_prompt}],
                "temperature": 0.1,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        raw = data["choices"][0]["message"]["content"]

    conversations.append_message(conv, "assistant", f"[PLANNER-RAW]\n{raw}")

    import json
    steps = ["search_code", "edit_files", "run_tests"]
    brief = "Default plan"
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            steps = parsed.get("steps", steps)
            brief = parsed.get("brief_plan", brief)
    except Exception:
        pass

    ctx.plan = brief
    ctx.debug_log.append(f"Planner steps: {steps}")
    # v1: we ignore `steps` for branching; only store it so you can use later
    return ctx


async def run_code_search_step(ctx: ExecutionContext) -> ExecutionContext:
    conv = ctx.conversation or conversations.create_conversation(ctx.workspace_id)
    ctx.conversation = conv

    # search based on user_input and (optional) plan
    query = ctx.user_input
    code_hits = rag.search_code(ctx.workspace_id, query, 8)
    chat_hits = rag.search_conversation_history(ctx.workspace_id, query, 4)

    ctx.code_context = code_hits

    summary_prompt = (
        "You are a code search summarizer.\n"
        f"User query: {ctx.user_input}\n"
        f"High-level plan (if any): {ctx.plan}\n\n"
        "Given the following code snippets, summarize the most relevant parts for the user in <SUMMARY> tags, "
        "and list relevant file paths in <FILES> tags.\n"
    )

    code_block = []
    for i, hit in enumerate(code_hits):
        meta = hit["metadata"]
        code_block.append(
            f"[HIT {i}] FILE: {meta.get('path')}\n"
            f"{hit['document']}\n"
            "----"
        )

    messages_payload = [
        {"role": "system", "content": summary_prompt},
        {"role": "system", "content": "\n".join(code_block) or "(no code found)"},
    ]

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            LLM_ENDPOINT,
            json={"model": LLM_MODEL, "messages": messages_payload, "temperature": 0.2},
        )
        resp.raise_for_status()
        data = resp.json()
        summary = data["choices"][0]["message"]["content"]

    conversations.append_message(conv, "assistant", f"[CODE-SEARCH-SUMMARY]\n{summary}")
    ctx.debug_log.append("Code search summary generated.")
    return ctx


async def run_editor_step(ctx: ExecutionContext) -> ExecutionContext:
    """
    V1: editor suggests edits in natural language.
    V2: translate into structured edit operations and apply via utils/fs + sandbox/tools.
    """
    conv = ctx.conversation or conversations.create_conversation(ctx.workspace_id)
    ctx.conversation = conv

    if not ctx.code_context:
        ctx.debug_log.append("Editor: no code context available, skipping.")
        return ctx

    editor_prompt = (
        "You are a code editing assistant. The user wants the following:\n"
        f"{ctx.user_input}\n\n"
        "You have the following code snippets (from previous step), and you should propose specific edits.\n"
        "Respond with:\n"
        "- A high-level explanation\n"
        "- Concrete file paths to edit\n"
        "- Suggested code changes in fenced code blocks.\n"
        "IMPORTANT: Do NOT assume you can actually apply the edits; only propose patches."
    )

    code_block = []
    for i, hit in enumerate(ctx.code_context):
        meta = hit["metadata"]
        code_block.append(
            f"[CONTEXT {i}] FILE: {meta.get('path')}\n"
            f"{hit['document']}\n"
            "----"
        )

    messages_payload = [
        {"role": "system", "content": editor_prompt},
        {"role": "system", "content": "\n".join(code_block)},
    ]

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            LLM_ENDPOINT,
            json={"model": LLM_MODEL, "messages": messages_payload, "temperature": 0.2},
        )
        resp.raise_for_status()
        data = resp.json()
        edit_suggestion = data["choices"][0]["message"]["content"]

    conversations.append_message(conv, "assistant", f"[EDITOR-SUGGESTION]\n{edit_suggestion}")
    ctx.edits.append({"suggestion": edit_suggestion})
    ctx.debug_log.append("Editor produced edit suggestions.")
    return ctx


async def run_tester_step(ctx: ExecutionContext) -> ExecutionContext:
    """
    V1: tester only suggests what tests or commands to run.
    V2: actually run tests via sandbox / executor.
    """
    conv = ctx.conversation or conversations.create_conversation(ctx.workspace_id)
    ctx.conversation = conv

    tester_prompt = (
        "You are a testing assistant. Based on the user request and any edit suggestions, "
        "propose a list of commands (e.g., pytest, npm test, etc.) that should be run to validate changes.\n\n"
        f"User request: {ctx.user_input}\n"
        f"High-level plan: {ctx.plan}\n"
        f"Edits summary: {[e['suggestion'][:200] for e in ctx.edits]}\n\n"
        "Respond in a short paragraph and then a bullet list of commands."
    )

    messages_payload = [
        {"role": "system", "content": tester_prompt},
    ]

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            LLM_ENDPOINT,
            json={"model": LLM_MODEL, "messages": messages_payload, "temperature": 0.2},
        )
        resp.raise_for_status()
        data = resp.json()
        test_advice = data["choices"][0]["message"]["content"]

    conversations.append_message(conv, "assistant", f"[TESTER-ADVICE]\n{test_advice}")
    ctx.test_results.append({"advice": test_advice})

    # For now, final answer = tester advice + maybe editor suggestion
    combined = []
    if ctx.edits:
        combined.append("### Proposed Code Changes\n" + ctx.edits[-1]["suggestion"])
    combined.append("### Testing Advice\n" + test_advice)
    ctx.final_answer = "\n\n".join(combined)

    return ctx
