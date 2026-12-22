"""Read the raw JSON files. The originals are never modified."""

import json
from pathlib import Path
from typing import Any

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: expected a JSON list")
    return data
