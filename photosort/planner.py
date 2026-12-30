"""Building the organisation plan. Planning reads files; it changes nothing."""

from __future__ import annotations

from pathlib import Path

from .collisions import destination_folder, unique_destination
from .config import PhotoSortConfig
from .dates import get_capture_date
from .hashing import sha256_file
from .models import Plan, PlanItem
from .scanner import scan_folder


def build_plan(
    source_root: str | Path,
    destination_root: str | Path,
    *,
    config: PhotoSortConfig | None = None,
    files=None,
) -> Plan:
    """Plan where every photo in ``source_root`` would go.

    Duplicate policy ``skip`` leaves later copies of identical content out
    of the plan and reports them as duplicates. Policy ``rename`` keeps
    every copy, renaming destinations so nothing collides. A file whose
    identical content already sits at its destination is always reported
    as a duplicate and skipped, under either policy. A file already in its
    correct date folder is reported as skipped, already organised.
    """
    settings = config or PhotoSortConfig()
    source = Path(source_root)
    destination = Path(destination_root)

    if files is None:
        # Only exclude the destination tree when it sits strictly inside
        # the source; organising a library in place (dest == source) must
        # still see its photos so already-sorted files can be reported.
        exclude_paths = []
        try:
            destination.resolve().relative_to(source.resolve())
            if destination.resolve() != source.resolve():
                exclude_paths = [destination]
        except (OSError, ValueError):
            exclude_paths = []
        scan = scan_folder(
            source,
            recursive=settings.recursive,
            include_extensions=settings.effective_include_extensions,
            exclude_extensions=settings.exclude_extensions,
            min_size=settings.min_size,
            exclude_paths=exclude_paths,
        )
        photo_files = scan.files
        skipped = scan.skipped
        scan_errors = scan.errors
    else:
        photo_files = sorted((Path(p) for p in files), key=lambda p: str(p).lower())
        skipped = []
        scan_errors = []

    plan = Plan(
        source_root=source,
        destination_root=destination,
        layout=settings.layout,
        duplicate_policy=settings.duplicate_policy,
        skipped=list(skipped),
        scan_errors=list(scan_errors),
    )

    seen_hashes: dict[str, Path] = {}
    taken_destinations: set[str] = set()

    for photo in photo_files:
        try:
            capture = get_capture_date(photo)
            size = photo.stat().st_size
            digest = sha256_file(photo)
        except OSError as exc:
            plan.items.append(
                PlanItem(
                    source=photo,
                    destination=None,
                    capture=None,
                    status="error",
                    reason=f"cannot read file ({exc})",
                )
            )
            continue

        folder = destination_folder(destination, capture.moment, settings.layout)
        wanted = folder / photo.name

        # Already sitting in the right place: nothing to do.
        try:
            already_there = photo.resolve() == wanted.resolve()
        except OSError:
            already_there = False
        if already_there:
            seen_hashes.setdefault(digest, photo)
            taken_destinations.add(str(wanted))
            plan.items.append(
                PlanItem(
                    source=photo,
                    destination=wanted,
                    capture=capture,
                    size_bytes=size,
                    sha256=digest,
                    status="skipped",
                    reason="already in its date folder",
                )
            )
            continue

        original = seen_hashes.get(digest)
        if original is not None and settings.duplicate_policy == "skip":
            plan.items.append(
                PlanItem(
                    source=photo,
                    destination=None,
                    capture=capture,
                    size_bytes=size,
                    sha256=digest,
                    status="duplicate",
                    reason="identical content to an earlier file",
                    duplicate_of=original,
                )
            )
            continue

        # Identical content already at the destination: never copy again.
        if wanted.exists() and wanted.is_file():
            try:
                existing_digest = sha256_file(wanted)
            except OSError:
                existing_digest = ""
            if existing_digest == digest:
                seen_hashes.setdefault(digest, photo)
                taken_destinations.add(str(wanted))
                plan.items.append(
                    PlanItem(
                        source=photo,
                        destination=wanted,
                        capture=capture,
                        size_bytes=size,
                        sha256=digest,
                        status="duplicate",
                        reason="identical file already at destination",
                        duplicate_of=wanted,
                    )
                )
                continue

        final_destination = unique_destination(wanted, taken_destinations)
        taken_destinations.add(str(final_destination))
        seen_hashes.setdefault(digest, photo)

        reasons = []
        if original is not None:
            reasons.append(f"duplicate content of {original.name}, kept by rename policy")
        if final_destination != wanted:
            reasons.append(f"renamed from {wanted.name} to avoid overwriting")
        plan.items.append(
            PlanItem(
                source=photo,
                destination=final_destination,
                capture=capture,
                size_bytes=size,
                sha256=digest,
                status="planned",
                reason="; ".join(reasons),
                duplicate_of=original,
            )
        )

    return plan
