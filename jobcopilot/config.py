from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "ollama": {
        "base_url": "http://127.0.0.1:11434",
        "model": "qwen2.5:7b-instruct",
        "embed_model": "nomic-embed-text",
        "timeout_seconds": 120,
        "max_retries": 2,
    },
    "server": {
        "host": "127.0.0.1",
        "port": 8091,
        "token_file": "data/server-token.txt",
        "allow_remote_without_token": False,
    },
    "agents": {
        "career": {"enabled": True, "max_steps": 4},
        "commerce": {"enabled": True, "max_steps": 4},
        "control": {"enabled": True, "max_steps": 3},
    },
    "worker": {"enabled": True, "poll_seconds": 5},
    "monitor": {"interval_seconds": 30},
    "privacy": {
        "redact_prompts_in_logs": True,
        "store_full_email_bodies": False,
    },
}


def default_config() -> dict[str, Any]:
    return deepcopy(DEFAULT_CONFIG)


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: Path | str | None) -> dict[str, Any]:
    if not path:
        return default_config()
    path = Path(path)
    if not path.exists():
        return default_config()
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object")
    return _merge(DEFAULT_CONFIG, data)


def save_config(config: dict[str, Any], path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
