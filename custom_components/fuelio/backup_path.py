"""Safe Home Assistant-local ZIP path resolution for configuration and options."""
from __future__ import annotations

from pathlib import Path


def resolve_backup_path(config_dir: str | Path, raw_path: str) -> Path:
    """Return canonical path, rejecting traversal or symlinks outside HA config."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("ZIP path is empty")
    root = Path(config_dir).resolve()
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(root):
        raise PermissionError("ZIP path must remain within Home Assistant config")
    return candidate
