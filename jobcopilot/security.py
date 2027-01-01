from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from .safety import scan_sensitive_identifiers


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def harden_permissions(data_dir: Path | str) -> list[str]:
    data_dir = Path(data_dir)
    changed: list[str] = []
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        data_dir.chmod(0o700)
        changed.append(f"{data_dir} -> 700")
    except OSError:
        pass
    for path in data_dir.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in {".db", ".json", ".log", ".txt", ".env", ".csv"} or path.name.endswith(
            ("-wal", "-shm")
        ):
            try:
                path.chmod(0o600)
                changed.append(f"{path} -> 600")
            except OSError:
                pass
    return changed


def _secret_keys(config: dict[str, Any]) -> list[str]:
    found: list[str] = []

    def walk(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = f"{path}.{key}" if path else str(key)
                lowered = str(key).lower()
                if any(word in lowered for word in ("password", "api_key", "secret", "token")):
                    if isinstance(child, str) and child.strip() and not child.strip().startswith("${"):
                        if lowered not in {"token_file", "max_tokens"}:
                            found.append(child_path)
                walk(child, child_path)

    walk(config, "")
    return found


def security_report(
    data_dir: Path | str,
    *,
    profile: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    data_dir = Path(data_dir)
    profile = profile or {}
    config = config or {}
    checks: list[dict[str, str]] = []

    def add(level: str, check: str, detail: str) -> None:
        checks.append({"level": level, "check": check, "detail": detail})

    if not data_dir.exists():
        add("bad", "data directory", "Does not exist. Run `jobcopilot init`.")
        return checks

    mode = _mode(data_dir)
    if mode & 0o077:
        add("warn", "data directory permissions", f"Mode {mode:o}; recommended 700.")
    else:
        add("ok", "data directory permissions", f"Mode {mode:o}.")

    token_file = data_dir / "server-token.txt"
    if token_file.exists():
        token_mode = _mode(token_file)
        if token_mode & 0o077:
            add("warn", "server token permissions", f"Mode {token_mode:o}; recommended 600.")
        else:
            add("ok", "server token permissions", f"Mode {token_mode:o}.")
    else:
        add("warn", "server token", "Not created yet. It will be created when the server starts.")

    db_path = data_dir / "jobcopilot.db"
    if db_path.exists() and _mode(db_path) & 0o077:
        add("warn", "database permissions", f"Mode {_mode(db_path):o}; recommended 600.")
    elif db_path.exists():
        add("ok", "database permissions", f"Mode {_mode(db_path):o}.")

    sensitive = scan_sensitive_identifiers(json.dumps(profile, ensure_ascii=False)) if profile else []
    if sensitive:
        add(
            "bad",
            "profile data minimization",
            "Identity/bank data found: " + ", ".join(sensitive) + ". Remove it and keep only file paths.",
        )
    else:
        add("ok", "profile data minimization", "No Aadhaar/PAN/bank-like number detected in the profile.")

    secrets = _secret_keys(config)
    if secrets:
        add(
            "warn",
            "plaintext config secrets",
            "Move these to environment variables: " + ", ".join(secrets),
        )
    else:
        add("ok", "config secrets", "No obvious plaintext secret values in config.json.")

    server = config.get("server", {})
    host = str(server.get("host", "127.0.0.1"))
    if host not in {"127.0.0.1", "::1", "localhost"}:
        add("warn", "network binding", f"Server host is {host}. Require a token and use Cloudflare Access or Tailscale.")
    else:
        add("ok", "network binding", "Localhost only by default.")

    ollama = config.get("ollama", {})
    base_url = str(ollama.get("base_url", "http://127.0.0.1:11434"))
    if not base_url.startswith(("http://127.0.0.1", "http://localhost", "https://127.0.0.1")):
        add("warn", "model endpoint", f"Ollama is remote ({base_url}); prompts leave this machine.")
    else:
        add("ok", "model endpoint", "Ollama is local by default.")

    backups = list(data_dir.glob("backup-*")) + list((data_dir / "backups").glob("*"))
    if backups:
        add("ok", "backups", f"{len(backups)} backup file(s) found. Verify restore separately.")
    else:
        add("warn", "backups", "No local backup found. Run deploy/backup.sh or create one regularly.")

    add(
        "warn",
        "disk encryption",
        "The app cannot verify this. Enable BitLocker, FileVault, LUKS or encrypted cloud volume.",
    )
    add(
        "warn",
        "remote availability",
        "A switched-off laptop cannot serve the app. 24/7 needs a VPS, mini-PC or Raspberry Pi.",
    )
    return checks


def format_report(checks: list[dict[str, str]]) -> str:
    icons = {"ok": "[ok]", "warn": "[warn]", "bad": "[fix]"}
    lines = ["# Security check", ""]
    for item in checks:
        lines.append(f"- {icons.get(item['level'], '[?]')} **{item['check']}**: {item['detail']}")
    lines.append("")
    if any(item["level"] == "bad" for item in checks):
        lines.append("Fix the [fix] items before using the app with real documents.")
    else:
        lines.append("No critical issue found by these local checks. This is not a security guarantee.")
    return "\n".join(lines) + "\n"
