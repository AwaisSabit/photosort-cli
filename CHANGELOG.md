# Changelog

## 1.0.0

First release.

- Scan a folder (recursively by default) for photo files, with clear
  reasons for every skipped file.
- Capture dates from EXIF via Pillow when available, with a clearly
  labelled file-time fallback.
- Dry-run planning by default; `--apply` copies, `--move` moves.
- Date-folder layouts: `YYYY/YYYY-MM-DD` or `YYYY/MM`.
- Exact duplicate detection by SHA-256 content hash, with skip or
  keep-and-rename policies.
- Filename collisions renamed with a numeric suffix, never overwritten.
- Include/exclude extension filters and a minimum-size filter.
- Summary reporting (counts by year and month, duplicates, skipped,
  errors, date range) with JSON and CSV report export.
- Undo manifest written on every apply run, with hash-checked reversal.
- Optional JSON/TOML config file; command-line flags override it.
- `photosort sample` generates a synthetic photo set with known dates
  for safe trials.
