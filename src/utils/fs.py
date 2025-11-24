# workbench/backend/src/utils/fs.py
import os
from dataclasses import dataclass
from typing import Iterable, List, Dict, Optional


DEFAULT_IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
}


TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx",
    ".json", ".yml", ".yaml", ".md", ".toml",
    ".ini", ".cfg", ".env", ".sql",
}


@dataclass
class FileInfo:
    root: str
    rel_path: str
    abs_path: str
    size_bytes: int
    ext: str


def is_ignored_dir(dirname: str, extra_ignores: Optional[List[str]] = None) -> bool:
    base = dirname.lower()
    ignore = set(DEFAULT_IGNORE_DIRS)
    if extra_ignores:
        ignore.update(x.lower() for x in extra_ignores)
    return base in ignore


def is_text_file(path: str) -> bool:
    _, ext = os.path.splitext(path)
    return ext.lower() in TEXT_EXTENSIONS


def walk_workspace(root: str, extra_ignores: Optional[List[str]] = None) -> Iterable[FileInfo]:
    root = os.path.abspath(root)

    for dirpath, dirnames, filenames in os.walk(root):
        # in-place filter so os.walk skips ignored dirs
        dirnames[:] = [d for d in dirnames if not is_ignored_dir(d, extra_ignores)]

        for fname in filenames:
            abs_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(abs_path, root)
            try:
                st = os.stat(abs_path)
            except FileNotFoundError:
                continue
            _, ext = os.path.splitext(abs_path)
            yield FileInfo(
                root=root,
                rel_path=rel_path.replace("\\", "/"),
                abs_path=abs_path,
                size_bytes=st.st_size,
                ext=ext.lower(),
            )


def read_text_snippet(path: str, max_chars: int = 4000) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""
