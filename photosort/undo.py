"""Reversing an apply run from its manifest, carefully."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from .hashing import sha256_file
from .manifest import read_manifest, save_manifest
from .models import UndoResult


def _prune_empty_folders(start: Path, stop_at: Path | None) -> None:
    """Remove now-empty date folders, walking up but never past the root."""
    current = start
    while True:
        if stop_at is not None:
            try:
                if current.resolve() == stop_at.resolve():
                    return
                current.resolve().relative_to(stop_at.resolve())
            except (OSError, ValueError):
                return
        try:
            current.rmdir()  # only succeeds when the folder is empty
        except OSError:
            return
        if current.parent == current:
            return
        current = current.parent


def undo_manifest(path: str | Path, *, verify_hash: bool = True) -> UndoResult:
    """Reverse the copies or moves recorded in a manifest.

    Copies are deleted only when their content still matches the manifest
    hash, so a file edited after organising is never destroyed. Moves go
    back to their original path and refuse to overwrite anything that has
    taken that path since. Progress is recorded in the manifest itself, so
    running undo again after a partial failure only retries what is left.
    """
    manifest_path = Path(path)
    payload = read_manifest(manifest_path)
    result = UndoResult(manifest_path=manifest_path)
    destination_root = payload.get("destination_root")
    stop_at = Path(destination_root) if destination_root else None

    entries = payload["entries"]
    for entry in reversed(entries):
        if entry.get("undone"):
            result.already_undone += 1
            continue
        source = Path(entry.get("source", ""))
        destination = Path(entry.get("destination", ""))
        action = entry.get("action", payload.get("action", "copy"))
        expected_hash = entry.get("sha256", "")

        if not destination.is_file():
            result.errors.append(f"destination missing, cannot undo: {destination}")
            continue
        if verify_hash and expected_hash:
            try:
                actual_hash = sha256_file(destination)
            except OSError as exc:
                result.errors.append(f"{destination}: cannot read file ({exc})")
                continue
            if actual_hash != expected_hash:
                result.errors.append(
                    f"{destination}: content changed since organising, left in place"
                )
                continue
        try:
            if action == "move":
                if source.exists():
                    result.errors.append(
                        f"original path is occupied again, not overwritten: {source}"
                    )
                    continue
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(source))
            else:
                destination.unlink()
        except OSError as exc:
            result.errors.append(f"{destination}: undo failed ({exc})")
            continue
        entry["undone"] = True
        result.reversed_count += 1
        _prune_empty_folders(destination.parent, stop_at)

    if result.reversed_count or not result.errors:
        if all(entry.get("undone") for entry in entries):
            payload["undone_at"] = datetime.now().isoformat(timespec="seconds")
        save_manifest(manifest_path, payload)
    return result
