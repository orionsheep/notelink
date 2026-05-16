from __future__ import annotations

from pathlib import Path


def ensure_inside(root: Path, target: Path) -> Path:
    root = root.resolve()
    target = target.resolve()
    if target != root and root not in target.parents:
        raise PermissionError("NoteLink Hermes tool refused access outside WIKI_PATH")
    return target

