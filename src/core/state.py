# workbench/backend/src/core/state.py
from dataclasses import dataclass
from typing import Optional

from workspace.registry import WorkspaceRegistry


@dataclass
class AppState:
    workspace_registry: WorkspaceRegistry


_state: Optional[AppState] = None


def init_state() -> AppState:
    global _state
    if _state is None:
        reg = WorkspaceRegistry()
        reg.load()
        _state = AppState(workspace_registry=reg)
    return _state


def get_state() -> AppState:
    if _state is None:
        return init_state()
    return _state
