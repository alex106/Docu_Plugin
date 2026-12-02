"""Resolve paths and keep them inside the project that contains script/."""

from __future__ import annotations

import os
from pathlib import Path


class PathRejected(ValueError):
    """A caller path that is empty or outside the project root."""


def project_root() -> Path:
    """Return the directory that contains script/html_renderer.py."""
    raw = os.environ.get("DOCU_PROJECT", "").strip()
    if raw:
        root = Path(raw).expanduser().resolve()
        if not (root / "script" / "html_renderer.py").is_file():
            raise PathRejected("DOCU_PROJECT does not contain script/html_renderer.py")
        return root
    cwd = Path.cwd().resolve()
    if (cwd / "script" / "html_renderer.py").is_file():
        return cwd
    raise PathRejected("project root was not found")


def resolve_inside(root: Path, raw: str) -> Path:
    """Resolve raw against root. Follow symlinks. Reject escapes."""
    if raw is None or str(raw).strip() == "":
        raise PathRejected("path is empty")
    base = Path(root).resolve()
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = base / candidate
    resolved = candidate.resolve()
    if resolved != base and base not in resolved.parents:
        raise PathRejected("path is outside the project")
    return resolved
