from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class OllamaError(RuntimeError):
    pass


@dataclass
class OllamaConfig:
    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:7b-instruct"
    timeout_seconds: int = 120
    max_retries: int = 2
    fallback_models: list[str] | None = None
    num_predict: int = 450
    num_ctx: int = 2048

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "OllamaConfig":
        data = data or {}
        fallbacks = data.get("fallback_models") or []
        if not isinstance(fallbacks, list):
            fallbacks = []
        return cls(
            base_url=str(data.get("base_url", cls.base_url)).rstrip("/"),
            model=str(data.get("model", cls.model)),
            timeout_seconds=int(data.get("timeout_seconds", cls.timeout_seconds)),
            max_retries=int(data.get("max_retries", cls.max_retries)),
            fallback_models=[str(name) for name in fallbacks if str(name).strip()],
            num_predict=int(data.get("num_predict", cls.num_predict)),
            num_ctx=int(data.get("num_ctx", cls.num_ctx)),
        )


def _request(config: OllamaConfig, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    url = config.base_url + path
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"} if data else {}
    request = urllib.request.Request(url, data=data, headers=headers, method="GET" if data is None else "POST")
    with urllib.request.urlopen(request, timeout=config.timeout_seconds) as response:
        body = response.read().decode("utf-8")
    parsed = json.loads(body)
    if not isinstance(parsed, dict):
        raise OllamaError("Ollama returned a non-object response")
    return parsed


def is_available(config: OllamaConfig) -> bool:
    try:
        _request(config, "/api/tags")
        return True
    except Exception:
        return False


def list_models(config: OllamaConfig) -> list[str]:
    try:
        data = _request(config, "/api/tags")
    except Exception as exc:
        raise OllamaError(f"Could not reach Ollama at {config.base_url}: {exc}") from exc
    models = data.get("models", [])
    return [str(item.get("name", "")) for item in models if isinstance(item, dict) and item.get("name")]


def chat(
    config: OllamaConfig,
    messages: list[dict[str, str]],
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
) -> str:
    options: dict[str, Any] = {"temperature": temperature}
    if config.num_predict and config.num_predict > 0:
        options["num_predict"] = int(config.num_predict)
    if config.num_ctx and config.num_ctx > 0:
        options["num_ctx"] = int(config.num_ctx)
    payload: dict[str, Any] = {
        "model": config.model,
        "messages": messages,
        "stream": False,
        "options": options,
    }
    if json_mode:
        payload["format"] = "json"

    candidates = [config.model] + [
        name for name in (config.fallback_models or []) if name and name != config.model
    ]
    last_error: Exception | None = None
    for candidate in candidates:
        payload["model"] = candidate
        for attempt in range(config.max_retries + 1):
            try:
                data = _request(config, "/api/chat", payload)
                message = data.get("message", {})
                content = message.get("content", "") if isinstance(message, dict) else ""
                if not str(content).strip():
                    raise OllamaError("Ollama returned an empty response")
                return str(content)
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 404 and candidate == config.model:
                    # The configured model is not pulled. Add installed
                    # models once, but keep the configured model first for the
                    # next call.
                    try:
                        installed = list_models(config)
                    except OllamaError:
                        installed = []
                    candidates.extend([name for name in installed if name not in candidates])
                    break
                if attempt < config.max_retries:
                    time.sleep(0.5 * (2**attempt))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OllamaError) as exc:
                last_error = exc
                if attempt < config.max_retries:
                    time.sleep(0.5 * (2**attempt))
    raise OllamaError(f"Ollama chat failed after retries: {last_error}") from last_error
