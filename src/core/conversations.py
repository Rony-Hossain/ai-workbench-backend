# workbench/backend/src/core/conversations.py
import json
import os
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Literal, Optional

from core import rag

LOG_ROOT = os.environ.get(
    "WORKBENCH_AGENT_LOG_DIR",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "logs", "agents")),
)


Role = Literal["system", "user", "assistant"]


@dataclass
class ConversationMessage:
    conversation_id: str
    role: Role
    content: str
    created_at: str  # ISO string
    index: int       # position in conversation


@dataclass
class Conversation:
    id: str
    workspace_id: str
    title: str
    created_at: str
    updated_at: str


def _conversation_file(conv_id: str) -> str:
    return os.path.join(LOG_ROOT, f"{conv_id}.jsonl")


def create_conversation(workspace_id: str, title: Optional[str] = None) -> Conversation:
    os.makedirs(LOG_ROOT, exist_ok=True)
    conv_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    conv = Conversation(
        id=conv_id,
        workspace_id=workspace_id,
        title=title or f"Conversation {conv_id[:8]}",
        created_at=now,
        updated_at=now,
    )
    # we don’t need a separate index file yet; JSONL per conversation is enough
    return conv


def append_message(conv: Conversation, role: Role, content: str) -> ConversationMessage:
    os.makedirs(LOG_ROOT, exist_ok=True)
    path = _conversation_file(conv.id)

    # determine next index
    idx = 0
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for idx, _ in enumerate(f, start=1):
                pass

    msg = ConversationMessage(
        conversation_id=conv.id,
        role=role,
        content=content,
        created_at=datetime.utcnow().isoformat(),
        index=idx,
    )

    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(msg), ensure_ascii=False) + "\n")

    # index into Chroma conversation collection
    rag.index_conversation_message(workspace_id=conv.workspace_id, msg=msg)

    return msg


def load_messages(conv_id: str, limit: Optional[int] = None) -> List[ConversationMessage]:
    path = _conversation_file(conv_id)
    if not os.path.exists(path):
        return []
    msgs: List[ConversationMessage] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            data = json.loads(line)
            msgs.append(ConversationMessage(**data))
    if limit is not None:
        return msgs[-limit:]
    return msgs
