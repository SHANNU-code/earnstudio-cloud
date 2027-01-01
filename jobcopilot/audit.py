from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .safety import redact_sensitive


def audit(path: Path | str, event: str, **fields: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "event": event,
    }
    for key, value in fields.items():
        if isinstance(value, str):
            record[key] = redact_sensitive(value)[:2000]
        elif isinstance(value, (int, float, bool)) or value is None:
            record[key] = value
        else:
            record[key] = redact_sensitive(json.dumps(value, ensure_ascii=False))[:2000]
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
