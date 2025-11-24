"""Container execution helpers (stubs) for sandboxed runs."""
import subprocess


def run_in_sandbox(cmd: str, timeout: int = 60):
    # In production, use container runtime APIs; this is a simple subprocess wrapper.
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
