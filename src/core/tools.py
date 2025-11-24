"""Utility tools for file and shell actions used by agents."""
import subprocess
from pathlib import Path


def write_file(path: str, content: str):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')
    return str(p)


def run_shell(cmd: str):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }
