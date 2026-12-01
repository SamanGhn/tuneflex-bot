from __future__ import annotations

import shutil
import time
import uuid
from pathlib import Path


def create_workspace(root: Path, user_id: int) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / str(user_id) / uuid.uuid4().hex
    workspace.mkdir(parents=True, exist_ok=False)
    return workspace


def safe_remove_workspace(workspace: str | Path | None, root: Path) -> None:
    if not workspace:
        return

    root = root.resolve()
    target = Path(workspace).resolve()
    if target == root or root not in target.parents:
        return
    if target.exists():
        shutil.rmtree(target)

    user_dir = target.parent
    if user_dir != root and user_dir.parent == root and user_dir.exists():
        try:
            user_dir.rmdir()
        except OSError:
            pass


def remove_expired_workspaces(root: Path, ttl_hours: int) -> None:
    if not root.exists():
        return

    cutoff = time.time() - ttl_hours * 3600
    for user_dir in root.iterdir():
        if not user_dir.is_dir():
            continue
        for workspace in user_dir.iterdir():
            if workspace.is_dir() and workspace.stat().st_mtime < cutoff:
                safe_remove_workspace(workspace, root)

