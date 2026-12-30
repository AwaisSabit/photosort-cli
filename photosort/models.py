"""Plain data types shared by the PhotoSort modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class CaptureDate:
    """A photo's capture moment and where that moment came from.

    ``source`` is ``"exif"`` when the date was read from the image metadata
    and ``"mtime"`` when it fell back to the file's modification time. The
    source is always carried through to the plan and reports so a fallback
    date is never presented as a proven capture date.
    """

    moment: datetime
    source: str

    @property
    def date_label(self) -> str:
        return self.moment.strftime("%Y-%m-%d")


@dataclass(frozen=True)
class SkippedFile:
    """A file the scanner saw but deliberately left out, with the reason."""

    path: Path
    reason: str


@dataclass
class ScanResult:
    """What a folder scan found."""

    source_root: Path
    files: list[Path] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def scanned_count(self) -> int:
        return len(self.files) + len(self.skipped)


@dataclass
class PlanItem:
    """One file's place in an organisation plan.

    ``status`` is one of ``planned``, ``duplicate``, ``skipped`` or
    ``error``. Only ``planned`` items are copied or moved by an apply run.
    """

    source: Path
    destination: Path | None
    capture: CaptureDate | None
    size_bytes: int = 0
    sha256: str = ""
    status: str = "planned"
    reason: str = ""
    duplicate_of: Path | None = None

    @property
    def is_planned(self) -> bool:
        return self.status == "planned" and self.destination is not None


@dataclass
class Plan:
    """A complete, reviewable plan. Building a plan changes nothing."""

    source_root: Path
    destination_root: Path
    layout: str
    duplicate_policy: str
    items: list[PlanItem] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    scan_errors: list[str] = field(default_factory=list)

    def _by_status(self, status: str) -> list[PlanItem]:
        return [item for item in self.items if item.status == status]

    @property
    def planned_items(self) -> list[PlanItem]:
        return [item for item in self.items if item.is_planned]

    @property
    def duplicate_items(self) -> list[PlanItem]:
        return self._by_status("duplicate")

    @property
    def skipped_items(self) -> list[PlanItem]:
        return self._by_status("skipped")

    @property
    def error_items(self) -> list[PlanItem]:
        return self._by_status("error")

    @property
    def scanned_count(self) -> int:
        return len(self.items) + len(self.skipped)


@dataclass
class ApplyResult:
    """Outcome of applying a plan."""

    action: str  # "copy" or "move"
    applied: list[PlanItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    manifest_path: Path | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class UndoResult:
    """Outcome of reversing an apply run from its manifest."""

    manifest_path: Path
    reversed_count: int = 0
    already_undone: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors
