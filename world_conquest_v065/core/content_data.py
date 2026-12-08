"""UI-independent loaders and validators for map/content metadata."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_json_object(path: Path, *, default: dict | None = None) -> dict:
    """Read a JSON object, returning a copy of default when the file is absent."""
    path = Path(path)
    if not path.is_file():
        if default is not None:
            return dict(default)
        raise FileNotFoundError(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def load_map_registry(path: Path, *, default_map_id: str = "world_1400") -> tuple[dict, dict]:
    """Load and validate the map registry and return (registry, definitions)."""
    registry = load_json_object(Path(path), default={"maps": []})
    from core.world_configuration import configuration_registry
    registry=configuration_registry(registry)
    maps = registry.get("maps")
    if not isinstance(maps, list):
        raise ValueError("Map registry requires a 'maps' list")
    definitions: dict[str, dict] = {}
    for index, item in enumerate(maps):
        if not isinstance(item, dict):
            raise ValueError(f"Map registry entry {index} must be an object")
        map_id = str(item.get("id", "")).strip()
        if not map_id:
            raise ValueError(f"Map registry entry {index} has no id")
        if map_id in definitions:
            raise ValueError(f"Duplicate map id in registry: {map_id}")
        if not str(item.get("map_file", "")).strip():
            raise ValueError(f"Map '{map_id}' has no map_file")
        definitions[map_id] = item
    if definitions and default_map_id not in definitions:
        raise ValueError(f"Default map '{default_map_id}' is missing from the map registry")
    return registry, definitions


def load_connection_types(path: Path) -> dict[str, str]:
    """Load edge classifications, normalizing every value to land or sea."""
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = load_json_object(path)
    except (OSError, ValueError, TypeError):
        raise
    return {str(key): ("sea" if str(value).lower() == "sea" else "land")
            for key, value in data.items()}


def load_location_names(path: Path) -> dict[str, str]:
    """Load editable `internal_id | display name` text records."""
    path = Path(path)
    names: dict[str, str] = {}
    if not path.is_file():
        return names
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        key, value = (part.strip() for part in line.split("|", 1))
        if key and value:
            names[key] = value
    return names


def resolve_map_paths(base_dir: Path, definition: dict[str, Any]) -> tuple[Path, Path | None]:
    """Resolve registry paths relative to the game directory."""
    base = Path(base_dir)
    map_file = base / str(definition["map_file"])
    background_value = definition.get("background_file")
    background = base / str(background_value) if background_value else None
    return map_file, background
