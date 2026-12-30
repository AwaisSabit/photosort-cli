# PhotoSort

Organise a messy photo folder into clean date folders, by the date each
photo was actually taken:

```
organised-photos/
  2023/
    2023-11-02/
      autumn-street.jpg
  2024/
    2024-05-06/
      garden-lunch.jpg
  2025/
    2025-06-30/
      beach-day.png
      beach-sunset.jpg
```

PhotoSort is a small Python command-line tool with no required
dependencies. It reads the capture date from EXIF metadata when Pillow is
installed, falls back to the file's modification time otherwise, and
labels every date with its source (`[exif]` or `[mtime]`) so you always
know which dates are proven and which are a best effort.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Safety first: dry run by default

Every `scan` run is a **dry run** unless you add `--apply`. A dry run
reads your files, prints the complete plan (every source, every
destination, every duplicate and skip with its reason) and a summary, and
changes nothing at all — it does not even create the destination folder.

When you do apply:

- Files are **copied** by default. Moving is opt-in with `--move`.
- Nothing is ever overwritten. If a destination name is taken by
  different content, the incoming file is renamed (`photo_1.jpg`) and the
  plan shows that before you apply.
- Duplicates are detected by content hash (SHA-256), not by name. Exact
  duplicates are skipped and reported, or kept with
  `--duplicate-policy rename`.
- Every apply run writes an **undo manifest** (JSON) inside the
  destination folder. `photosort undo <manifest>` reverses the run:
  copies are deleted only if their content still matches the manifest
  hash, and moved files go back to their original paths without
  overwriting anything that took their place.

## Install

Requires Python 3.10 or newer.

```bash
git clone https://github.com/AwaisSabit/photosort-cli.git
cd photosort-cli
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[exif]"         # Pillow, for EXIF capture dates
```

Without Pillow (`pip install -e .`) the tool still works fully; dates
simply come from file modification times and are labelled `[mtime]`.

## Try it safely with sample photos

Generate a synthetic photo set with known dates (including one exact
duplicate, a nested folder, and a text file that should be skipped), then
plan, apply and undo against it:

```bash
photosort sample sample-photos
photosort scan sample-photos --dest organised-photos            # dry run
photosort scan sample-photos --dest organised-photos --apply    # copy for real
photosort undo organised-photos/.photosort-manifest-<timestamp>.json
```

The sample command refuses to write into a non-empty folder unless you
pass `--force`, so it cannot scatter test files through a real library.

## Usage

```bash
# Plan only (dry run): recursive scan, YYYY/YYYY-MM-DD folders
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised

# Apply with copies, then optionally move instead
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised --apply
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised --apply --move

# Month folders (YYYY/MM) instead of day folders
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised --layout year-month

# Only JPEGs, skip anything under 50 KB, top level only
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised \
    --include .jpg,.jpeg --min-size 50KB --no-recursive

# Keep every duplicate copy instead of skipping duplicates
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised \
    --duplicate-policy rename

# Save reports while planning
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised \
    --report-json report.json --report-csv report.csv
```

### Options

| Option | Meaning |
| --- | --- |
| `--dest PATH` | Destination library folder (required) |
| `--dry-run` | Show the plan, change nothing (the default) |
| `--apply` | Actually copy or move the planned files |
| `--move` | Move instead of copying (takes effect with `--apply`) |
| `--layout year-date\|year-month` | `YYYY/YYYY-MM-DD` (default) or `YYYY/MM` |
| `--recursive` / `--no-recursive` | Scan subfolders (default) or top level only |
| `--include .jpg,.png` | Only these extensions (repeatable) |
| `--exclude .gif` | Never these extensions (repeatable) |
| `--min-size 50KB` | Skip files smaller than this (`2048`, `50KB`, `2MiB`) |
| `--duplicate-policy skip\|rename` | Skip exact duplicates (default) or keep all copies |
| `--config PATH` | JSON or TOML config file (flags override it) |
| `--report-json PATH` | Write a JSON summary + per-file report |
| `--report-csv PATH` | Write a CSV per-file report |
| `--manifest PATH` | Undo manifest location (default: inside `--dest`) |
| `--quiet` | Summary only, no file-by-file plan |

Exit codes: `0` success, `1` some files hit errors, `2` bad usage or a
missing source, manifest or config file.

### Config file

Defaults can live in a JSON or TOML file; command-line flags override it.
See `examples/photosort.json`:

```json
{"layout": "year-date", "recursive": true,
 "include_extensions": [".jpg", ".jpeg", ".png"],
 "exclude_extensions": [".gif"], "min_size": "10KB",
 "duplicate_policy": "skip"}
```

```bash
photosort scan ~/Pictures/camera-roll --dest ~/Pictures/organised \
    --config examples/photosort.json
```

### Undo

```bash
photosort undo organised-photos/.photosort-manifest-20261230-121500.json
```

Undo records its progress in the manifest, so running it again is a safe
no-op, and re-running after a partial failure only retries what is left.
Empty date folders left behind are pruned; the destination folder itself
is kept.

## How dates and duplicates work

- **Capture date:** EXIF `DateTimeOriginal`, then `DateTimeDigitized`,
  then `DateTime` (via Pillow). If none is readable, the file's
  modification time is used and labelled `[mtime]` in the plan and
  reports.
- **Duplicates:** SHA-256 of file contents. Two files with identical
  bytes are duplicates whatever their names or dates. A file whose
  identical content already sits at its destination is reported as a
  duplicate and skipped, so re-running an apply is harmless.
- **Collisions:** same destination name, different content → renamed
  with a numeric suffix, never overwritten.
- **Already organised:** a file already in its correct date folder is
  reported as skipped, so pointing PhotoSort at its own output is safe.

## Honest limits

- EXIF reading needs Pillow and a file that actually carries EXIF.
  Screenshots, downloads and many PNGs have no capture date; those use
  file time, which changes when files are copied between devices.
- HEIC/HEIF files are scanned by extension, but Pillow cannot read their
  EXIF without extra plugins, so they normally fall back to file time.
- Duplicate detection is exact-content only. Visually similar photos
  (burst shots, resized copies) are not detected.
- Dates are naive local times, as cameras record them; no timezone
  conversion is attempted.
- Symbolic links are skipped rather than followed.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
```

The logic lives in importable modules separate from the CLI
(`photosort.scanner`, `photosort.dates`, `photosort.planner`,
`photosort.apply`, `photosort.undo`, `photosort.reports`,
`photosort.samples`), so it can be reused or tested without the command
line. Tests use synthetic files and generated images in temporary
folders; they never touch real photos.

## License

MIT. See `LICENSE`.
