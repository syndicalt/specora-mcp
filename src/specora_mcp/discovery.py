"""Auto-discover specora project root and domains directory."""
from __future__ import annotations

from pathlib import Path
from typing import Optional


def find_project_root(start: Path, max_depth: int = 20) -> Optional[Path]:
    """Walk up from start looking for a directory containing domains/.
    Returns the project root (parent of domains/) or None.
    """
    current = start.resolve()
    for _ in range(max_depth):
        if (current / "domains").is_dir():
            return current
        parent = current.parent
        if parent == current:
            break
        current = parent
    return None


def find_domains_dir(start: Path, override: Optional[str] = None) -> Optional[Path]:
    """Find the domains directory.
    If override is provided, use it directly (must exist).
    Otherwise, auto-discover by walking up from start.
    """
    if override:
        p = Path(override)
        return p if p.is_dir() else None
    root = find_project_root(start)
    if root:
        return root / "domains"
    return None
