"""Exporting a plan as JSON or CSV for records and spreadsheets."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import Plan
from .reports import summarize

CSV_COLUMNS = [
    "source",
    "destination",
    "status",
    "capture_date",
    "date_source",
    "size_bytes",
    "sha256",
    "duplicate_of",
    "reason",
]


def plan_rows(plan: Plan) -> list[dict]:
    """One flat row per photo file, plus one per skipped file."""
    rows: list[dict] = []
    for item in plan.items:
        rows.append(
            {
                "source": str(item.source),
                "destination": str(item.destination) if item.destination else "",
                "status": item.status,
                "capture_date": (
                    item.capture.moment.isoformat(timespec="seconds")
                    if item.capture
                    else ""
                ),
                "date_source": item.capture.source if item.capture else "",
                "size_bytes": item.size_bytes,
                "sha256": item.sha256,
                "duplicate_of": str(item.duplicate_of) if item.duplicate_of else "",
                "reason": item.reason,
            }
        )
    for skipped in plan.skipped:
        rows.append(
            {
                "source": str(skipped.path),
                "destination": "",
                "status": "skipped",
                "capture_date": "",
                "date_source": "",
                "size_bytes": "",
                "sha256": "",
                "duplicate_of": "",
                "reason": skipped.reason,
            }
        )
    return rows


def export_json(plan: Plan, path: str | Path) -> Path:
    """Write the summary and every row to a JSON report."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summarize(plan), "items": plan_rows(plan)}
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def export_csv(plan: Plan, path: str | Path) -> Path:
    """Write one row per file to a CSV report."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(plan_rows(plan))
    return target
