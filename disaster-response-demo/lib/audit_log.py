from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path


def log_decision(log_dir: Path, decision: dict) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "decisions.jsonl"
    entry = {"logged_at": datetime.now().isoformat(timespec="seconds"), **decision}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def read_recent(log_dir: Path, limit: int = 20) -> list[dict]:
    path = log_dir / "decisions.jsonl"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        lines = f.readlines()
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(out))
