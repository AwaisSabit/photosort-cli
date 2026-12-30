# Contributing

Thanks for looking at PhotoSort. It is a small, safety-first tool, and
contributions that keep it that way are welcome.

## Ground rules

- **Never weaken the safety defaults.** Dry run by default, copy before
  move, no silent overwrites, and every apply run leaves an undo
  manifest. A change that breaks one of these needs a very good reason.
- **Label uncertainty.** A date that came from file time must stay
  labelled as such; never present a fallback as a proven capture date.
- **No new required dependencies.** The core tool runs on the standard
  library alone. Pillow stays optional, for EXIF reading.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
```

## Making a change

1. Add or update tests first where practical. Tests use synthetic files
   in temporary folders; never commit real photos or generated samples.
2. Run the full suite: `python -m pytest`.
3. Try the sample flow by hand:
   `photosort sample /tmp/sample-photos`, then a dry run, an apply and an
   undo against it.
4. Keep commit messages plain and descriptive, saying what changed and
   why.

## Reporting a problem

Please include the command you ran, the summary output, your Python
version, and whether Pillow was installed. If a date looks wrong, say
whether the plan labelled it `[exif]` or `[mtime]` — that distinction
usually explains it.
