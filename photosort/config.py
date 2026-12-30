"""Settings for a PhotoSort run, with optional config-file support.

A config file is plain JSON or TOML with any of these keys::

    layout              "year-date" (default) or "year-month"
    recursive           true (default) or false
    include_extensions  [".jpg", ".png"]  (default: common photo types)
    exclude_extensions  [".gif"]
    min_size            bytes, or a string such as "50KB"
    duplicate_policy    "skip" (default) or "rename"

Command-line flags always override the file, and the file overrides the
built-in defaults.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

LAYOUTS = ("year-date", "year-month")
DUPLICATE_POLICIES = ("skip", "rename")

DEFAULT_EXTENSIONS = frozenset(
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".tif",
        ".tiff",
        ".webp",
        ".heic",
        ".heif",
    }
)

_SIZE_PATTERN = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([kmgt]?i?b?)?\s*$", re.IGNORECASE)
_SIZE_MULTIPLIERS = {
    "": 1,
    "b": 1,
    "kb": 1_000,
    "mb": 1_000_000,
    "gb": 1_000_000_000,
    "tb": 1_000_000_000_000,
    "kib": 1024,
    "mib": 1024**2,
    "gib": 1024**3,
    "tib": 1024**4,
    "k": 1_000,
    "m": 1_000_000,
    "g": 1_000_000_000,
}


def normalize_extensions(values) -> set[str]:
    """Normalise extension spellings to a set like ``{".jpg", ".png"}``.

    Accepts a comma-separated string or an iterable of strings, with or
    without the leading dot, in any case.
    """
    if values is None:
        return set()
    if isinstance(values, str):
        values = values.split(",")
    normalised: set[str] = set()
    for value in values:
        for part in str(value).split(","):
            part = part.strip().lower()
            if not part:
                continue
            if not part.startswith("."):
                part = "." + part
            normalised.add(part)
    return normalised


def parse_size(value) -> int:
    """Parse a byte size such as ``2048``, ``"50KB"`` or ``"2MiB"``."""
    if isinstance(value, bool):
        raise ValueError(f"invalid size: {value!r}")
    if isinstance(value, (int, float)):
        if value < 0:
            raise ValueError(f"size must not be negative: {value!r}")
        return int(value)
    match = _SIZE_PATTERN.match(str(value))
    if not match:
        raise ValueError(f"invalid size: {value!r} (try 2048, 50KB or 2MiB)")
    number, unit = match.groups()
    multiplier = _SIZE_MULTIPLIERS.get((unit or "").lower())
    if multiplier is None:
        raise ValueError(f"unknown size unit in {value!r}")
    return int(float(number) * multiplier)


@dataclass
class PhotoSortConfig:
    """Resolved settings for one run."""

    layout: str = "year-date"
    recursive: bool = True
    include_extensions: set[str] | None = None  # None means the defaults
    exclude_extensions: set[str] = field(default_factory=set)
    min_size: int = 0
    duplicate_policy: str = "skip"

    def __post_init__(self) -> None:
        if self.layout not in LAYOUTS:
            raise ValueError(f"layout must be one of {LAYOUTS}, got {self.layout!r}")
        if self.duplicate_policy not in DUPLICATE_POLICIES:
            raise ValueError(
                f"duplicate_policy must be one of {DUPLICATE_POLICIES}, "
                f"got {self.duplicate_policy!r}"
            )
        if self.include_extensions is not None:
            self.include_extensions = normalize_extensions(self.include_extensions)
        self.exclude_extensions = normalize_extensions(self.exclude_extensions)
        self.min_size = parse_size(self.min_size)
        self.recursive = bool(self.recursive)

    @property
    def effective_include_extensions(self) -> set[str]:
        if self.include_extensions is None:
            return set(DEFAULT_EXTENSIONS)
        return set(self.include_extensions)


_CONFIG_KEYS = {
    "layout",
    "recursive",
    "include_extensions",
    "include",
    "exclude_extensions",
    "exclude",
    "min_size",
    "duplicate_policy",
}


def config_from_dict(data: dict) -> PhotoSortConfig:
    """Build a config from a decoded JSON/TOML mapping, rejecting typos."""
    if not isinstance(data, dict):
        raise ValueError("config file must contain a table of settings")
    unknown = set(data) - _CONFIG_KEYS
    if unknown:
        raise ValueError(f"unknown config keys: {', '.join(sorted(unknown))}")
    kwargs: dict = {}
    if "layout" in data:
        kwargs["layout"] = data["layout"]
    if "recursive" in data:
        kwargs["recursive"] = data["recursive"]
    include = data.get("include_extensions", data.get("include"))
    if include is not None:
        kwargs["include_extensions"] = include
    exclude = data.get("exclude_extensions", data.get("exclude"))
    if exclude is not None:
        kwargs["exclude_extensions"] = exclude
    if "min_size" in data:
        kwargs["min_size"] = data["min_size"]
    if "duplicate_policy" in data:
        kwargs["duplicate_policy"] = data["duplicate_policy"]
    return PhotoSortConfig(**kwargs)


def load_config(path: str | Path) -> PhotoSortConfig:
    """Load settings from a ``.json`` or ``.toml`` config file."""
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"config file not found: {config_path}")
    suffix = config_path.suffix.lower()
    if suffix == ".json":
        data = json.loads(config_path.read_text(encoding="utf-8"))
    elif suffix == ".toml":
        import tomllib

        with config_path.open("rb") as handle:
            data = tomllib.load(handle)
    else:
        raise ValueError(f"config file must be .json or .toml, got {config_path.name}")
    return config_from_dict(data)
