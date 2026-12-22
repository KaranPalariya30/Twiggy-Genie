"""Run from the repository root: python -m scripts.import_dataset.seed_database"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import func, select

from commerce_api.db.session import get_session_factory
from commerce_api.models import Dish, Restaurant
from scripts.import_dataset.import_dishes import import_dishes
from scripts.import_dataset.import_restaurants import import_restaurants
from scripts.import_dataset.inspect_dataset import RAW_DIR, load_records
from scripts.import_dataset.validate_dataset import validate

REPORT_PATH = RAW_DIR.parent / "processed" / "import_report.json"


def seed(raw_dir: Path, dry_run: bool) -> dict[str, Any]:
    restaurants, dishes, errors = validate(
        load_records(raw_dir / "restaurants.json"), load_records(raw_dir / "dishes.json")
    )
    report: dict[str, Any] = {"dry_run": dry_run, "errors": errors}
    if errors:
        return report

    # One transaction: any failure rolls back the whole import.
    with get_session_factory()() as session:
        report["restaurants"] = dict(import_restaurants(session, restaurants))
        report["dishes"] = dict(import_dishes(session, dishes))
        report["database_totals"] = {
            "restaurants": session.scalar(select(func.count()).select_from(Restaurant)),
            "dishes": session.scalar(select(func.count()).select_from(Dish)),
        }
        if dry_run:
            session.rollback()
        else:
            session.commit()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Import the Twiggy Genie dataset")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--dry-run", action="store_true", help="do everything, then roll back")
    args = parser.parse_args()

    report = seed(args.raw_dir, args.dry_run)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    shown = {**report, "errors": report["errors"][:20], "error_count": len(report["errors"])}
    print(json.dumps(shown, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
