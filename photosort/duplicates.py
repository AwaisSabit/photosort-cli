"""Grouping files that hold exactly the same bytes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DuplicateGroup:
    """Files sharing one content hash; ``original`` is the first by path."""

    sha256: str
    original: Path
    duplicates: tuple[Path, ...]

    @property
    def all_files(self) -> tuple[Path, ...]:
        return (self.original,) + self.duplicates


def find_duplicate_groups(file_hashes: dict[Path, str]) -> list[DuplicateGroup]:
    """Group paths by hash, keeping only hashes seen more than once."""
    by_hash: dict[str, list[Path]] = {}
    for path, digest in file_hashes.items():
        if digest:
            by_hash.setdefault(digest, []).append(Path(path))
    groups: list[DuplicateGroup] = []
    for digest in sorted(by_hash):
        paths = sorted(by_hash[digest], key=lambda p: str(p).lower())
        if len(paths) > 1:
            groups.append(
                DuplicateGroup(
                    sha256=digest,
                    original=paths[0],
                    duplicates=tuple(paths[1:]),
                )
            )
    groups.sort(key=lambda group: str(group.original).lower())
    return groups


def duplicate_originals(file_hashes: dict[Path, str]) -> dict[Path, Path]:
    """Map each duplicate file to the original it duplicates."""
    mapping: dict[Path, Path] = {}
    for group in find_duplicate_groups(file_hashes):
        for duplicate in group.duplicates:
            mapping[duplicate] = group.original
    return mapping
