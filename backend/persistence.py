from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


APP_DIR_NAME = "NovelAIGenerator"
STATE_FILE_NAME = "state.json"


def _state_file() -> Path:
    appdata = os.getenv("APPDATA")
    if appdata:
        base = Path(appdata)
    else:
        base = Path.home() / ".novel-ai-generator"
    state_dir = base / APP_DIR_NAME
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir / STATE_FILE_NAME


def load_state() -> dict[str, Any]:
    path = _state_file()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(data: dict[str, Any]) -> None:
    path = _state_file()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
