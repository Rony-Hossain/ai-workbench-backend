# workbench/backend/src/core/rag.py
import os
from typing import Any, Dict, List

from chromadb import Client
from chromadb.config import Settings

from utils.fs import FileInfo, read_text_snippet, is_text_file
from core.conversations import ConversationMessage


def get_chroma_client() -> Client:
    url = os.environ.get("CHROMA_URL", "http://chroma:8000")
    host_port = url.replace("http://", "").replace("https://", "")
    if ":" in host_port:
        host, port_str = host_port.split(":", 1)
        port = int(port_str)
    else:
        host, port = host_port, 8000

    return Client(
        Settings(
            chroma_api_impl="rest",
            chroma_server_host=host,
            chroma_server_http_port=port,
        )
    )


def code_collection_name(workspace_id: str) -> str:
    prefix = os.environ.get("CHROMA_COLLECTION_PREFIX", "workbench")
    return f"{prefix}_code_{workspace_id}"


def chat_collection_name(workspace_id: str) -> str:
    prefix = os.environ.get("CHROMA_COLLECTION_PREFIX", "workbench")
    return f"{prefix}_chat_{workspace_id}"


# ---------- CODE INDEX ----------

def index_code_files(workspace_id: str, files: List[FileInfo]) -> int:
    client = get_chroma_client()
    coll = client.get_or_create_collection(code_collection_name(workspace_id))

    docs: List[str] = []
    ids: List[str] = []
    metadatas: List[Dict[str, Any]] = []

    for f in files:
        if not os.path.isfile(f.abs_path):
            continue
        if not is_text_file(f.abs_path):
            continue

        content = read_text_snippet(f.abs_path, max_chars=4000)
        if not content.strip():
            continue

        doc_id = f"code:{workspace_id}:{f.rel_path}"
        docs.append(content)
        ids.append(doc_id)
        metadatas.append(
            {
                "kind": "code",
                "workspace_id": workspace_id,
                "path": f.rel_path,
                "size": f.size_bytes,
                "ext": f.ext,
            }
        )

    if docs:
        coll.add(documents=docs, ids=ids, metadatas=metadatas)

    return len(docs)


def search_code(workspace_id: str, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
    client = get_chroma_client()
    coll = client.get_or_create_collection(code_collection_name(workspace_id))

    res = coll.query(query_texts=[query], n_results=n_results)
    out: List[Dict[str, Any]] = []
    ids = res.get("ids", [[]])[0]
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    dists = res.get("distances", [[]])[0] if "distances" in res else [None] * len(ids)

    for i in range(len(ids)):
        out.append(
            {
                "id": ids[i],
                "document": docs[i],
                "metadata": metas[i],
                "distance": dists[i],
            }
        )
    return out


# ---------- CONVERSATION INDEX ----------

def index_conversation_message(workspace_id: str, msg: ConversationMessage) -> None:
    client = get_chroma_client()
    coll = client.get_or_create_collection(chat_collection_name(workspace_id))

    doc_id = f"chat:{workspace_id}:{msg.conversation_id}:{msg.index}"
    coll.add(
        ids=[doc_id],
        documents=[msg.content],
        metadatas=[
            {
                "kind": "chat",
                "workspace_id": workspace_id,
                "conversation_id": msg.conversation_id,
                "role": msg.role,
                "created_at": msg.created_at,
                "index": msg.index,
            }
        ],
    )


def search_conversation_history(
    workspace_id: str,
    query: str,
    n_results: int = 5,
) -> List[Dict[str, Any]]:
    client = get_chroma_client()
    coll = client.get_or_create_collection(chat_collection_name(workspace_id))

    res = coll.query(query_texts=[query], n_results=n_results)
    out: List[Dict[str, Any]] = []
    ids = res.get("ids", [[]])[0]
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    dists = res.get("distances", [[]])[0] if "distances" in res else [None] * len(ids)

    for i in range(len(ids)):
        out.append(
            {
                "id": ids[i],
                "document": docs[i],
                "metadata": metas[i],
                "distance": dists[i],
            }
        )
    return out
