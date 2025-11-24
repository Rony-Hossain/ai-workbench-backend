# workbench/backend/src/workspace/registry.py
import os
import uuid
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

import yaml


REGISTRY_FILE = os.environ.get(
    "WORKBENCH_REGISTRY_FILE",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "workspace_registry.yaml")),
)


@dataclass
class WorkspaceEntry:
    id: str
    name: str
    path: str
    description: str | None = None
    last_indexed: str | None = None  # ISO datetime string


class WorkspaceRegistry:
    def __init__(self) -> None:
        self._by_id: Dict[str, WorkspaceEntry] = {}
        self._by_path: Dict[str, WorkspaceEntry] = {}

    # ---------- persistence ----------
    def load(self) -> None:
        if not os.path.exists(REGISTRY_FILE):
            return
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        for item in data.get("workspaces", []):
            ws = WorkspaceEntry(**item)
            self._by_id[ws.id] = ws
            self._by_path[os.path.abspath(ws.path)] = ws

    def save(self) -> None:
        data = {
            "workspaces": [asdict(ws) for ws in self._by_id.values()],
        }
        os.makedirs(os.path.dirname(REGISTRY_FILE), exist_ok=True)
        with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False)

    # ---------- API ----------
    def list(self) -> List[WorkspaceEntry]:
        return list(self._by_id.values())

    def get(self, ws_id: str) -> Optional[WorkspaceEntry]:
        return self._by_id.get(ws_id)

    def get_by_path(self, path: str) -> Optional[WorkspaceEntry]:
        return self._by_path.get(os.path.abspath(path))

    def ensure(self, path: str, name: Optional[str] = None, description: Optional[str] = None) -> WorkspaceEntry:
        abs_path = os.path.abspath(path)
        existing = self.get_by_path(abs_path)
        if existing:
            return existing

        ws_id = str(uuid.uuid4())
        entry = WorkspaceEntry(
            id=ws_id,
            name=name or os.path.basename(abs_path) or ws_id,
            path=abs_path,
            description=description,
        )
        self._by_id[ws_id] = entry
        self._by_path[abs_path] = entry
        self.save()
        return entry

    def update_last_indexed(self, ws_id: str, iso_ts: str) -> None:
        ws = self._by_id.get(ws_id)
        if not ws:
            return
        ws.last_indexed = iso_ts
        self.save()
