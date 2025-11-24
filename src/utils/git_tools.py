"""Git-aware indexing helpers (stubs)."""
from subprocess import run, PIPE


def list_tracked_files(path='.'):
    try:
        r = run(['git','-C', path, 'ls-files'], stdout=PIPE, stderr=PIPE, text=True)
        if r.returncode == 0:
            return r.stdout.splitlines()
    except Exception:
        return []
    return []
