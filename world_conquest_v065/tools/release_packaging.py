"""Shared release inclusion policy. Legacy is never shipped."""
from pathlib import Path

def include_release_file(path, root):
    path, root = Path(path), Path(root)
    relative = path.relative_to(root)
    parts = relative.parts
    if not path.is_file() or any(p.lower() == "legacy" for p in parts):
        return False
    if "__pycache__" in parts or path.suffix.lower() in (".pyc", ".pyo", ".log"):
        return False
    if path.name.endswith("_candidate.json") or path.name.startswith("package_v"):
        return False
    if "validation_current" in parts and any(p.endswith("_candidate") or p == "editor_config_v151" or p.startswith("editor_v") for p in parts):
        return False
    return True
