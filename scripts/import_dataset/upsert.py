"""Insert new rows and update changed ones, so a re-run creates no duplicates."""

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from commerce_api.db.base import Base


def upsert(session: Session, model: type[Base], rows: list[dict[str, Any]]) -> Counter[str]:
    result: Counter[str] = Counter(inserted=0, updated=0, unchanged=0)
    ids = [row["id"] for row in rows]
    existing = {item.id: item for item in session.scalars(select(model).where(model.id.in_(ids)))}
    for row in rows:
        item = existing.get(row["id"])
        if item is None:
            session.add(model(**row))
            result["inserted"] += 1
            continue
        changed = {key: value for key, value in row.items() if getattr(item, key) != value}
        for key, value in changed.items():
            setattr(item, key, value)
        result["updated" if changed else "unchanged"] += 1
    session.flush()
    return result
