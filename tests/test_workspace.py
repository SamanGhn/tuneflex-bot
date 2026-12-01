import time
from pathlib import Path

from music_bot.workspace import (
    create_workspace,
    remove_expired_workspaces,
    safe_remove_workspace,
)


def test_workspace_is_created_and_removed_inside_root(tmp_path: Path) -> None:
    root = tmp_path / "work"
    workspace = create_workspace(root, 42)
    (workspace / "track.mp3").write_bytes(b"audio")

    safe_remove_workspace(workspace, root)

    assert not workspace.exists()


def test_cleanup_only_removes_expired_workspaces(tmp_path: Path) -> None:
    root = tmp_path / "work"
    old_workspace = create_workspace(root, 1)
    new_workspace = create_workspace(root, 2)
    old_time = time.time() - 3 * 3600
    old_workspace.touch()
    import os

    os.utime(old_workspace, (old_time, old_time))

    remove_expired_workspaces(root, ttl_hours=2)

    assert not old_workspace.exists()
    assert new_workspace.exists()


def test_safe_remove_ignores_paths_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "work"
    outside = tmp_path / "keep"
    outside.mkdir()

    safe_remove_workspace(outside, root)

    assert outside.exists()

