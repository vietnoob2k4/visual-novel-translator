"""Non-secret preferences. Keys and dialogue are never automatically written to disk."""

from dataclasses import asdict
import json
import os
from pathlib import Path

from .core import Settings


def config_path():
    base = Path(os.environ.get("APPDATA", Path.home() / ".config"))
    return base / "VNTranslator" / "settings.json"


def load_preferences(path=None):
    try:
        data = json.loads((path or config_path()).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_preferences(settings: Settings, textractor: str, path=None):
    data = asdict(settings)
    data.pop("api_key")
    data["textractor"] = textractor
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
