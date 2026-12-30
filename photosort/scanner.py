"""Finding photo files in a folder, with clear reasons for every skip."""

from __future__ import annotations

import os
from pathlib import Path

from .config import DEFAULT_EXTENSIONS, normalize_extensions
from .models import ScanResult, SkippedFile


def _is_within(path: Path, roots: list[Path]) -> bool:
    resolved = path.resolve()
    for root in roots:
        try:
            resolved.relative_to(root.resolve())
        except ValueError:
            continue
        return True
    return False


def scan_folder(
    source: str | Path,
    *,
    recursive: bool = True,
    include_extensions=None,
    exclude_extensions=None,
    min_size: int = 0,
    exclude_paths=None,
) -> ScanResult:
    """Scan ``source`` for photo files.

    Every regular file found is either returned in ``files`` or listed in
    ``skipped`` with the reason it was left out (wrong extension, excluded
    extension, below the minimum size, or a symbolic link). Symbolic links
    are never followed, so a link loop cannot trap the scan. Paths under
    ``exclude_paths`` (for example a destination folder inside the source)
    are ignored entirely.
    """
    source_root = Path(source)
    if not source_root.exists():
        raise FileNotFoundError(f"source folder not found: {source_root}")
    if not source_root.is_dir():
        raise NotADirectoryError(f"source is not a folder: {source_root}")

    include = (
        set(DEFAULT_EXTENSIONS)
        if include_extensions is None
        else normalize_extensions(include_extensions)
    )
    exclude = normalize_extensions(exclude_extensions)
    excluded_roots = [Path(p) for p in (exclude_paths or [])]

    candidates: list[Path] = []
    errors: list[str] = []
    if recursive:
        for dirpath, dirnames, filenames in os.walk(source_root):
            # Deterministic order, and never descend into linked folders or
            # into an excluded destination tree.
            dirnames[:] = sorted(
                name
                for name in dirnames
                if not (Path(dirpath) / name).is_symlink()
                and not _is_within(Path(dirpath) / name, excluded_roots)
            )
            for name in sorted(filenames):
                candidates.append(Path(dirpath) / name)
    else:
        try:
            entries = sorted(source_root.iterdir(), key=lambda p: p.name.lower())
        except OSError as exc:
            raise OSError(f"cannot read source folder {source_root}: {exc}") from exc
        candidates = [entry for entry in entries if entry.is_file() or entry.is_symlink()]

    result = ScanResult(source_root=source_root, errors=errors)
    for path in candidates:
        if excluded_roots and _is_within(path, excluded_roots):
            continue
        if path.is_symlink():
            result.skipped.append(SkippedFile(path, "symbolic link, not followed"))
            continue
        if not path.is_file():
            continue
        extension = path.suffix.lower()
        if extension in exclude:
            result.skipped.append(SkippedFile(path, f"excluded extension {extension}"))
            continue
        if extension not in include:
            label = extension or "(no extension)"
            result.skipped.append(SkippedFile(path, f"not a photo extension: {label}"))
            continue
        try:
            size = path.stat().st_size
        except OSError as exc:
            result.errors.append(f"{path}: cannot read file details ({exc})")
            continue
        if size < min_size:
            result.skipped.append(
                SkippedFile(path, f"below minimum size ({size} < {min_size} bytes)")
            )
            continue
        result.files.append(path)

    result.files.sort(key=lambda p: str(p).lower())
    result.skipped.sort(key=lambda item: str(item.path).lower())
    return result
