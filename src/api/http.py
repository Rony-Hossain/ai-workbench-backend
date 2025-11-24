# workbench/backend/src/api/http.py
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from core.state import get_state
from utils.fs import walk_workspace
from workspace.loader import load_workspace
from core import rag

from core.graph import create_default_graph, run_graph
from core.conversations import Conversation

router = APIRouter()

class ChatRequest(BaseModel):
    workspace_id: str
    conversation_id: str | None = None
    query: str


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str


class WorkspaceCreateRequest(BaseModel):
    path: str
    name: str | None = None
    description: str | None = None


class WorkspaceRead(BaseModel):
    id: str
    name: str
    path: str
    description: str | None = None
    last_indexed: str | None = None


class SearchResponseItem(BaseModel):
    path: str
    snippet: str
    score: float | None = None


@router.post("/workspaces", response_model=WorkspaceRead)
def create_workspace(body: WorkspaceCreateRequest):
    state = get_state()
    entry = state.workspace_registry.ensure(
        path=body.path,
        name=body.name,
        description=body.description,
    )
    return WorkspaceRead(
        id=entry.id,
        name=entry.name,
        path=entry.path,
        description=entry.description,
        last_indexed=entry.last_indexed,
    )


@router.get("/workspaces", response_model=list[WorkspaceRead])
def list_workspaces():
    state = get_state()
    items = []
    for ws in state.workspace_registry.list():
        items.append(
            WorkspaceRead(
                id=ws.id,
                name=ws.name,
                path=ws.path,
                description=ws.description,
                last_indexed=ws.last_indexed,
            )
        )
    return items


@router.post("/workspaces/{workspace_id}/index")
def index_workspace(workspace_id: str):
    state = get_state()
    entry = state.workspace_registry.get(workspace_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Workspace not found")

    loaded = load_workspace(entry)

    files = list(walk_workspace(loaded.root_path))
    count = rag.index_files(entry.id, files)

    state.workspace_registry.update_last_indexed(
        entry.id, datetime.utcnow().isoformat()
    )

    return {"workspace_id": entry.id, "indexed_files": count}


@router.get("/search", response_model=list[SearchResponseItem])
def search(
    workspace_id: str = Query(...),
    q: str = Query(..., min_length=2),
    limit: int = Query(5, ge=1, le=20),
):
    state = get_state()
    entry = state.workspace_registry.get(workspace_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Workspace not found")

    results = rag.search(workspace_id, q, n_results=limit)
    out: list[SearchResponseItem] = []
    for r in results:
        meta = r["metadata"]
        out.append(
            SearchResponseItem(
                path=meta["path"],
                snippet=r["document"],
                score=r.get("distance"),
            )
        )
    return out


@router.post("/chat", response_model=ChatResponse)
async def chat_with_workspace(body: ChatRequest):
    state = get_state()
    entry = state.workspace_registry.get(body.workspace_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Workspace not found")

    graph = create_default_graph(body.workspace_id)

    conv: Conversation | None = None
    # v1: if conversation_id is provided, we just reconstruct a lightweight Conversation object
    if body.conversation_id:
        conv = Conversation(
            id=body.conversation_id,
            workspace_id=body.workspace_id,
            title=f"Conversation {body.conversation_id[:8]}",
            created_at="",
            updated_at="",
        )

    result = await run_graph(graph, user_input=body.query, conv=conv)

    return ChatResponse(
        conversation_id=result.conversation.id,
        answer=result.answer,
    )
