"""Shared helpers: synthetic files with known contents and dates."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest


def make_file(path: Path, content: bytes = b"photo-bytes", moment: datetime | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    if moment is not None:
        stamp = moment.timestamp()
        os.utime(path, (stamp, stamp))
    return path


def make_jpeg(path: Path, moment: datetime, colour=(120, 160, 90)) -> Path:
    """A real JPEG carrying an EXIF DateTimeOriginal (needs Pillow)."""
    Image = pytest.importorskip("PIL.Image")
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (64, 48), colour)
    exif = Image.Exif()
    exif[36867] = moment.strftime("%Y:%m:%d %H:%M:%S")
    image.save(path, format="JPEG", exif=exif.tobytes())
    stamp = moment.timestamp()
    os.utime(path, (stamp, stamp))
    return path


@pytest.fixture()
def photo_factory(tmp_path):
    """Create files under a fresh source folder inside tmp_path."""

    def factory(name: str, content: bytes = b"photo-bytes", moment=None) -> Path:
        return make_file(tmp_path / "source" / name, content, moment)

    return factory
