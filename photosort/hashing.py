"""Content hashing, the basis of duplicate detection."""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_BYTES = 1024 * 1024


def sha256_file(path: str | Path, *, chunk_bytes: int = _CHUNK_BYTES) -> str:
    """SHA-256 hex digest of a file's contents, read in chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_bytes)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def hash_files(paths) -> tuple[dict[Path, str], dict[Path, str]]:
    """Hash many files, collecting per-file errors instead of failing."""
    hashes: dict[Path, str] = {}
    errors: dict[Path, str] = {}
    for path in paths:
        photo = Path(path)
        try:
            hashes[photo] = sha256_file(photo)
        except OSError as exc:
            errors[photo] = str(exc)
    return hashes, errors
