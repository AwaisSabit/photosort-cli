"""Command line interface.

Three commands:

``photosort scan SOURCE --dest DEST``   plan first (dry run by default),
                                        add ``--apply`` to copy, ``--move``
                                        to move instead of copying
``photosort undo MANIFEST``             reverse an earlier apply run
``photosort sample FOLDER``             generate synthetic photos to try on

Exit codes: 0 for success, 1 when files hit errors, 2 for bad usage or a
missing source, manifest or config file.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .apply import apply_plan
from .config import PhotoSortConfig, load_config, normalize_extensions, parse_size
from .exporters import export_csv, export_json
from .formatting import format_plan, format_summary
from .planner import build_plan
from .samples import generate_samples
from .undo import undo_manifest


def _size_argument(text: str) -> int:
    try:
        return parse_size(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="photosort",
        description=(
            "Organise photos into date folders by capture date. "
            "Every run is a dry run until you add --apply."
        ),
    )
    parser.add_argument("--version", action="version", version=f"photosort {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser(
        "scan", help="plan (dry run) or apply an organisation run"
    )
    scan.add_argument("source", help="folder containing the photos")
    scan.add_argument("--dest", required=True, help="destination library folder")
    mode = scan.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="show the plan and change nothing (the default)",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="actually copy (or move) the planned files",
    )
    scan.add_argument(
        "--move",
        action="store_true",
        help="move files instead of copying (only takes effect with --apply)",
    )
    scan.add_argument(
        "--layout",
        choices=("year-date", "year-month"),
        default=None,
        help="destination folders: YYYY/YYYY-MM-DD (default) or YYYY/MM",
    )
    recursion = scan.add_mutually_exclusive_group()
    recursion.add_argument(
        "--recursive",
        dest="recursive",
        action="store_true",
        default=None,
        help="scan subfolders too (the default)",
    )
    recursion.add_argument(
        "--no-recursive",
        dest="recursive",
        action="store_false",
        help="only scan the top level of the source folder",
    )
    scan.add_argument(
        "--include",
        action="append",
        metavar="EXTS",
        help="only these extensions, comma separated, e.g. .jpg,.png (repeatable)",
    )
    scan.add_argument(
        "--exclude",
        action="append",
        metavar="EXTS",
        help="never these extensions, comma separated (repeatable)",
    )
    scan.add_argument(
        "--min-size",
        type=_size_argument,
        default=None,
        metavar="SIZE",
        help="skip files smaller than this, e.g. 2048, 50KB, 2MiB",
    )
    scan.add_argument(
        "--duplicate-policy",
        choices=("skip", "rename"),
        default=None,
        help="skip identical duplicates (default) or keep every copy, renamed",
    )
    scan.add_argument("--config", metavar="PATH", help="JSON or TOML config file")
    scan.add_argument("--report-json", metavar="PATH", help="write a JSON report here")
    scan.add_argument("--report-csv", metavar="PATH", help="write a CSV report here")
    scan.add_argument(
        "--manifest",
        metavar="PATH",
        help="where to write the undo manifest (default: inside --dest)",
    )
    scan.add_argument(
        "--quiet",
        action="store_true",
        help="print only the summary, not the file-by-file plan",
    )

    undo = subparsers.add_parser("undo", help="reverse an apply run from its manifest")
    undo.add_argument("manifest", help="manifest JSON written by an apply run")

    sample = subparsers.add_parser(
        "sample", help="generate synthetic sample photos with known dates"
    )
    sample.add_argument("folder", help="folder to create the sample photos in")
    sample.add_argument(
        "--force",
        action="store_true",
        help="write into the folder even if it is not empty",
    )
    return parser


def _resolve_config(args) -> PhotoSortConfig:
    """Config file first, then command-line flags on top."""
    config = load_config(args.config) if args.config else PhotoSortConfig()
    if args.layout is not None:
        config.layout = args.layout
    if args.recursive is not None:
        config.recursive = args.recursive
    if args.include:
        config.include_extensions = normalize_extensions(args.include)
    if args.exclude:
        config.exclude_extensions = normalize_extensions(args.exclude)
    if args.min_size is not None:
        config.min_size = args.min_size
    if args.duplicate_policy is not None:
        config.duplicate_policy = args.duplicate_policy
    # Re-validate after mutation.
    return PhotoSortConfig(
        layout=config.layout,
        recursive=config.recursive,
        include_extensions=config.include_extensions,
        exclude_extensions=config.exclude_extensions,
        min_size=config.min_size,
        duplicate_policy=config.duplicate_policy,
    )


def _run_scan(args) -> int:
    source = Path(args.source)
    if not source.exists():
        print(f"error: source folder not found: {source}", file=sys.stderr)
        return 2
    if not source.is_dir():
        print(f"error: source is not a folder: {source}", file=sys.stderr)
        return 2
    try:
        config = _resolve_config(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    plan = build_plan(source, Path(args.dest), config=config)
    action = "move" if args.move else "copy"
    dry_run = not args.apply

    if not args.quiet:
        print(format_plan(plan, action=action))
        print()
    print(format_summary(plan, action=action, dry_run=dry_run))

    for error in plan.scan_errors:
        print(f"error: {error}", file=sys.stderr)

    try:
        if args.report_json:
            print(f"JSON report: {export_json(plan, args.report_json)}")
        if args.report_csv:
            print(f"CSV report: {export_csv(plan, args.report_csv)}")
    except OSError as exc:
        print(f"error: could not write report ({exc})", file=sys.stderr)
        return 1

    if dry_run:
        return 1 if (plan.error_items or plan.scan_errors) else 0

    result = apply_plan(plan, move=args.move, manifest_path=args.manifest)
    verb = "Moved" if args.move else "Copied"
    print(f"{verb}: {len(result.applied)} file(s)")
    if result.manifest_path is not None:
        print(f"Undo manifest: {result.manifest_path}")
        print(f"To reverse this run: photosort undo {result.manifest_path}")
    for error in result.errors:
        print(f"error: {error}", file=sys.stderr)
    return 0 if result.ok and not plan.error_items else 1


def _run_undo(args) -> int:
    try:
        result = undo_manifest(args.manifest)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Reversed: {result.reversed_count} file(s)")
    if result.already_undone:
        print(f"Already undone earlier: {result.already_undone} file(s)")
    for error in result.errors:
        print(f"error: {error}", file=sys.stderr)
    return 0 if result.ok else 1


def _run_sample(args) -> int:
    try:
        created = generate_samples(args.folder, force=args.force)
    except (OSError, FileExistsError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Created {len(created)} sample file(s) in {args.folder}")
    for path in created:
        print(f"  {path}")
    print()
    print("Try it safely:")
    print(f"  photosort scan {args.folder} --dest organised-photos")
    print(f"  photosort scan {args.folder} --dest organised-photos --apply")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _run_scan(args)
    if args.command == "undo":
        return _run_undo(args)
    if args.command == "sample":
        return _run_sample(args)
    parser.print_help()  # pragma: no cover - subparsers are required
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
