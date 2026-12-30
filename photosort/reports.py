"""Summarising a plan into honest headline numbers."""

from __future__ import annotations

from collections import Counter

from .models import Plan


def summarize(plan: Plan) -> dict:
    """Counts for a plan: scanned, planned, duplicates, skipped, errors.

    Year and month counts cover the files that would be organised, so they
    describe the destination library the run would produce. The date range
    covers every dated photo that was planned or found to be a duplicate.
    """
    planned = plan.planned_items
    duplicates = plan.duplicate_items
    dated = [item for item in planned + duplicates if item.capture is not None]

    by_year: Counter[str] = Counter()
    by_month: Counter[str] = Counter()
    for item in planned:
        if item.capture is not None:
            by_year[item.capture.moment.strftime("%Y")] += 1
            by_month[item.capture.moment.strftime("%Y-%m")] += 1

    date_sources: Counter[str] = Counter(
        item.capture.source for item in dated if item.capture is not None
    )
    moments = sorted(item.capture.moment for item in dated if item.capture is not None)

    return {
        "source": str(plan.source_root),
        "destination": str(plan.destination_root),
        "layout": plan.layout,
        "duplicate_policy": plan.duplicate_policy,
        "files_scanned": plan.scanned_count,
        "photo_files": len(plan.items),
        "planned": len(planned),
        "duplicates": len(duplicates),
        "skipped": len(plan.skipped) + len(plan.skipped_items),
        "errors": len(plan.error_items) + len(plan.scan_errors),
        "planned_bytes": sum(item.size_bytes for item in planned),
        "by_year": dict(sorted(by_year.items())),
        "by_month": dict(sorted(by_month.items())),
        "date_sources": dict(sorted(date_sources.items())),
        "date_range": {
            "earliest": moments[0].strftime("%Y-%m-%d") if moments else None,
            "latest": moments[-1].strftime("%Y-%m-%d") if moments else None,
        },
    }
