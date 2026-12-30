"""Applying a plan: copy by default, move only when asked, always with a manifest."""

from __future__ import annotations

import shutil
from pathlib import Path

from .hashing import sha256_file
from .manifest import unique_manifest_path, write_manifest
from .models import ApplyResult, Plan


def apply_plan(
    plan: Plan,
    *,
    move: bool = False,
    manifest_path: str | Path | None = None,
) -> ApplyResult:
    """Copy (or move) every planned file and record an undo manifest.

    Nothing is ever overwritten: if a destination has appeared since the
    plan was built, that file is reported as an error and left alone.
    Copies are hash-checked after writing. The manifest is written even
    when nothing needed doing, so an apply run always leaves a record.
    """
    action = "move" if move else "copy"
    result = ApplyResult(action=action)
    entries: list[dict] = []

    plan.destination_root.mkdir(parents=True, exist_ok=True)

    for item in plan.planned_items:
        destination = item.destination
        assert destination is not None  # planned items always have one
        if destination.exists():
            result.errors.append(
                f"{item.source}: destination already exists, not overwritten: {destination}"
            )
            continue
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if move:
                shutil.move(str(item.source), str(destination))
            else:
                shutil.copy2(item.source, destination)
                if item.sha256 and sha256_file(destination) != item.sha256:
                    destination.unlink(missing_ok=True)
                    result.errors.append(
                        f"{item.source}: copy failed its hash check and was removed"
                    )
                    continue
        except OSError as exc:
            result.errors.append(f"{item.source}: {action} failed ({exc})")
            continue
        result.applied.append(item)
        entries.append(
            {
                "source": str(item.source),
                "destination": str(destination),
                "action": action,
                "sha256": item.sha256,
                "size_bytes": item.size_bytes,
                "capture_date": item.capture.moment.isoformat() if item.capture else None,
                "date_source": item.capture.source if item.capture else None,
                "undone": False,
            }
        )

    target_manifest = (
        Path(manifest_path)
        if manifest_path is not None
        else unique_manifest_path(plan.destination_root)
    )
    try:
        result.manifest_path = write_manifest(
            target_manifest,
            action=action,
            source_root=plan.source_root,
            destination_root=plan.destination_root,
            entries=entries,
        )
    except (OSError, FileExistsError) as exc:
        result.errors.append(f"could not write undo manifest: {exc}")

    return result
