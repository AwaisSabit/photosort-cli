"""Destination paths and filename collision handling.

The rule everywhere in PhotoSort: an existing file is never overwritten
silently. When a name is taken, the newcomer is renamed with a numeric
suffix (``photo_1.jpg``, ``photo_2.jpg``, ...) and the plan shows the
renamed destination before anything is applied.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


def destination_folder(destination_root: str | Path, moment: datetime, layout: str) -> Path:
    """Folder for a capture moment under the chosen layout.

    ``year-date`` gives ``YYYY/YYYY-MM-DD`` and ``year-month`` gives
    ``YYYY/MM``.
    """
    root = Path(destination_root)
    if layout == "year-date":
        return root / moment.strftime("%Y") / moment.strftime("%Y-%m-%d")
    if layout == "year-month":
        return root / moment.strftime("%Y") / moment.strftime("%m")
    raise ValueError(f"unknown layout: {layout!r}")


def unique_destination(destination: str | Path, taken: set[str] | None = None) -> Path:
    """Return ``destination`` or the first free ``name_N`` variant of it.

    A path counts as taken when it exists on disk or appears in ``taken``
    (the destinations already promised to earlier files in the plan).
    """
    candidate = Path(destination)
    taken_keys = taken or set()

    def is_taken(path: Path) -> bool:
        return path.exists() or str(path) in taken_keys

    if not is_taken(candidate):
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    counter = 1
    while True:
        renamed = candidate.with_name(f"{stem}_{counter}{suffix}")
        if not is_taken(renamed):
            return renamed
        counter += 1
