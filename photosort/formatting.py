"""Plain terminal output: readable in any terminal, no extra dependencies."""

from __future__ import annotations

from .models import Plan
from .reports import summarize


def human_bytes(size: int) -> str:
    """A short human size such as ``812 B``, ``4.2 KB`` or ``1.3 MB``."""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1000 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1000
    return f"{value:.1f} TB"  # pragma: no cover - loop always returns


def format_plan(plan: Plan, *, action: str = "copy") -> str:
    """The file-by-file plan, oldest photo first."""
    lines: list[str] = []
    ordered = sorted(
        plan.items,
        key=lambda item: (
            item.capture.moment.isoformat() if item.capture else "9999",
            str(item.source).lower(),
        ),
    )
    for item in ordered:
        date_label = item.capture.date_label if item.capture else "unknown date"
        source_label = item.capture.source if item.capture else "-"
        if item.status == "planned":
            lines.append(
                f"{date_label} [{source_label}] {item.source} -> {item.destination}"
            )
            if item.reason:
                lines.append(f"    note: {item.reason}")
        elif item.status == "duplicate":
            lines.append(
                f"{date_label} [{source_label}] {item.source} "
                f"(duplicate of {item.duplicate_of}, skipped)"
            )
        elif item.status == "skipped":
            lines.append(f"{date_label} [{source_label}] {item.source} (skipped: {item.reason})")
        else:
            lines.append(f"{item.source} (error: {item.reason})")
    for skipped in plan.skipped:
        lines.append(f"{skipped.path} (skipped: {skipped.reason})")
    if not lines:
        lines.append("No files found.")
    return "\n".join(lines)


def format_summary(plan: Plan, *, action: str = "copy", dry_run: bool = True) -> str:
    """Headline numbers for a plan, with the safety note spelled out."""
    summary = summarize(plan)
    date_range = summary["date_range"]
    if date_range["earliest"]:
        range_text = f"{date_range['earliest']} to {date_range['latest']}"
    else:
        range_text = "no dated photos"
    lines = [
        f"Scanned: {summary['files_scanned']} file(s) in {summary['source']}",
        f"Planned: {summary['planned']} photo(s) to {action} "
        f"({human_bytes(summary['planned_bytes'])}) into {summary['destination']}",
        f"Duplicates: {summary['duplicates']}  "
        f"Skipped: {summary['skipped']}  Errors: {summary['errors']}",
        f"Capture dates: {range_text}",
    ]
    sources = summary["date_sources"]
    if sources:
        detail = ", ".join(f"{name}: {count}" for name, count in sources.items())
        lines.append(f"Date sources: {detail}")
    if summary["by_year"]:
        years = ", ".join(
            f"{year}: {count}" for year, count in summary["by_year"].items()
        )
        lines.append(f"Planned by year: {years}")
    if summary["by_month"]:
        months = ", ".join(
            f"{month}: {count}" for month, count in summary["by_month"].items()
        )
        lines.append(f"Planned by month: {months}")
    if dry_run:
        lines.append(
            "Dry run: nothing was copied, moved or deleted. "
            "Re-run with --apply to do it for real."
        )
    return "\n".join(lines)
