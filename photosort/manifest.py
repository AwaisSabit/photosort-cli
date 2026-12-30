"""The undo manifest written by every apply run.

A manifest is a small JSON file recording exactly what was copied or
moved, where it went, and the content hash at the time. Undo trusts the
manifest only after checking the files still match it.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

MANIFEST_VERSION = 1
MANIFEST_BASENAME = ".photosort-manifest"


def unique_manifest_path(destination_root: str | Path, *, now: datetime | None = None) -> Path:
    """A fresh manifest path inside the destination, never overwriting one."""
    root = Path(destination_root)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    candidate = root / f"{MANIFEST_BASENAME}-{stamp}.json"
    counter = 1
    while candidate.exists():
        candidate = root / f"{MANIFEST_BASENAME}-{stamp}-{counter}.json"
        counter += 1
    return candidate


def write_manifest(
    path: str | Path,
    *,
    action: str,
    source_root: str | Path,
    destination_root: str | Path,
    entries: list[dict],
    overwrite: bool = False,
) -> Path:
    """Write a manifest, refusing to replace an existing one by default."""
    manifest_path = Path(path)
    if manifest_path.exists() and not overwrite:
        raise FileExistsError(f"manifest already exists: {manifest_path}")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": MANIFEST_VERSION,
        "tool": "photosort",
        "action": action,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_root": str(source_root),
        "destination_root": str(destination_root),
        "entries": entries,
    }
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def read_manifest(path: str | Path) -> dict:
    """Read and sanity-check a manifest file."""
    manifest_path = Path(path)
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest not found: {manifest_path}")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"manifest is not valid JSON: {manifest_path} ({exc})") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"manifest has an unexpected shape: {manifest_path}")
    if payload.get("version") != MANIFEST_VERSION:
        raise ValueError(
            f"unsupported manifest version {payload.get('version')!r} in {manifest_path}"
        )
    if not isinstance(payload.get("entries"), list):
        raise ValueError(f"manifest entries are missing in {manifest_path}")
    return payload


def save_manifest(path: str | Path, payload: dict) -> None:
    """Persist an updated manifest (used by undo to record progress)."""
    Path(path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
