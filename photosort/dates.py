"""Reading a photo's capture date: EXIF first, file time as a labelled fallback."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .models import CaptureDate

# EXIF tag numbers, in the order they are trusted:
# 36867 DateTimeOriginal, 36868 DateTimeDigitized, 306 DateTime.
EXIF_DATE_TAGS = (36867, 36868, 306)
_EXIF_IFD = 0x8769

_EXIF_FORMATS = (
    "%Y:%m:%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y:%m:%d",
    "%Y-%m-%d",
)


def parse_exif_datetime(value) -> datetime | None:
    """Parse an EXIF date string, returning ``None`` when it is unusable."""
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", "ignore")
    text = str(value).strip().strip("\x00").strip()
    if not text or text.startswith("0000"):
        return None
    for fmt in _EXIF_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def exif_available() -> bool:
    """True when Pillow is installed, so EXIF dates can be read."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        return False
    return True


def read_exif_date(path: str | Path) -> datetime | None:
    """Return the EXIF capture date of an image, or ``None``.

    ``None`` covers every honest failure: Pillow not installed, the file is
    not a readable image, or the image carries no usable date tag. Callers
    fall back to the file time and label it as such.
    """
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            if not exif:
                return None
            for tag in EXIF_DATE_TAGS:
                parsed = parse_exif_datetime(exif.get(tag))
                if parsed is not None:
                    return parsed
            # Some cameras store the original date inside the EXIF IFD.
            try:
                ifd = exif.get_ifd(_EXIF_IFD)
            except Exception:
                ifd = {}
            for tag in EXIF_DATE_TAGS:
                parsed = parse_exif_datetime(ifd.get(tag))
                if parsed is not None:
                    return parsed
    except Exception:
        return None
    return None


def get_capture_date(path: str | Path) -> CaptureDate:
    """Best capture date for a file, with its source clearly labelled."""
    photo = Path(path)
    exif_date = read_exif_date(photo)
    if exif_date is not None:
        return CaptureDate(moment=exif_date, source="exif")
    modified = datetime.fromtimestamp(photo.stat().st_mtime)
    return CaptureDate(moment=modified, source="mtime")
