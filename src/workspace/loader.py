# workbench/backend/src/workspace/loader.py
import os
from dataclasses import dataclass
from typing import Optional

from .registry import WorkspaceEntry


@dataclass
class LoadedWorkspace:
    entry: WorkspaceEntry
    root_path: str


def load_workspace(entry: WorkspaceEntry) -> LoadedWorkspace:
    root = os.path.abspath(entry.path)
    if not os.path.isdir(root):
        raise FileNotFoundError(f"Workspace directory does not exist: {root}")
    return LoadedWorkspace(entry=entry, root_path=root)
