"""Scanner behaviour and capture-date extraction with labelled fallback."""

from datetime import datetime

import pytest

from photosort.dates import get_capture_date, parse_exif_datetime, read_exif_date
from photosort.scanner import scan_folder
from tests.conftest import make_file, make_jpeg


def test_scan_finds_photos_recursively_by_default(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "nested" / "deep" / "b.png", b"b")
    result = scan_folder(tmp_path)
    assert [p.name for p in result.files] == ["a.jpg", "b.png"]
    assert result.scanned_count == 2


def test_scan_non_recursive_skips_subfolders(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "nested" / "b.jpg", b"b")
    result = scan_folder(tmp_path, recursive=False)
    assert [p.name for p in result.files] == ["a.jpg"]


def test_scan_skips_non_photo_extensions_with_reason(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "notes.txt", b"text")
    make_file(tmp_path / "noextension", b"x")
    result = scan_folder(tmp_path)
    reasons = {item.path.name: item.reason for item in result.skipped}
    assert "not a photo extension: .txt" in reasons["notes.txt"]
    assert "(no extension)" in reasons["noextension"]
    assert len(result.files) == 1


def test_scan_include_extensions_limits_types(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "b.png", b"b")
    result = scan_folder(tmp_path, include_extensions={".png"})
    assert [p.name for p in result.files] == ["b.png"]


def test_scan_exclude_extensions_wins_over_include(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "b.gif", b"b")
    result = scan_folder(tmp_path, exclude_extensions={"gif"})
    assert [p.name for p in result.files] == ["a.jpg"]
    assert result.skipped[0].reason == "excluded extension .gif"


def test_scan_extension_matching_is_case_insensitive(tmp_path):
    make_file(tmp_path / "A.JPG", b"a")
    make_file(tmp_path / "B.PnG", b"b")
    result = scan_folder(tmp_path)
    assert len(result.files) == 2


def test_scan_min_size_filter(tmp_path):
    make_file(tmp_path / "small.jpg", b"x" * 10)
    make_file(tmp_path / "big.jpg", b"x" * 5000)
    result = scan_folder(tmp_path, min_size=1000)
    assert [p.name for p in result.files] == ["big.jpg"]
    assert "below minimum size" in result.skipped[0].reason


def test_scan_missing_source_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        scan_folder(tmp_path / "missing")


def test_scan_file_as_source_raises(tmp_path):
    photo = make_file(tmp_path / "a.jpg", b"a")
    with pytest.raises(NotADirectoryError):
        scan_folder(photo)


def test_scan_excludes_destination_tree(tmp_path):
    make_file(tmp_path / "a.jpg", b"a")
    make_file(tmp_path / "organised" / "2024" / "b.jpg", b"b")
    result = scan_folder(tmp_path, exclude_paths=[tmp_path / "organised"])
    assert [p.name for p in result.files] == ["a.jpg"]
    assert result.scanned_count == 1


def test_scan_does_not_follow_symlinks(tmp_path):
    target = make_file(tmp_path / "real.jpg", b"real")
    link = tmp_path / "link.jpg"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks not available here")
    result = scan_folder(tmp_path)
    assert [p.name for p in result.files] == ["real.jpg"]
    assert result.skipped[0].reason == "symbolic link, not followed"


def test_scan_empty_folder(tmp_path):
    result = scan_folder(tmp_path)
    assert result.files == []
    assert result.scanned_count == 0


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2024:05:06 13:20:00", datetime(2024, 5, 6, 13, 20)),
        ("2024-05-06 13:20:00", datetime(2024, 5, 6, 13, 20)),
        ("2024-05-06T13:20:00", datetime(2024, 5, 6, 13, 20)),
        ("2023:11:02", datetime(2023, 11, 2)),
        ("0000:00:00 00:00:00", None),
        ("not a date", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_exif_datetime(text, expected):
    assert parse_exif_datetime(text) == expected


def test_exif_date_is_read_and_labelled(tmp_path):
    moment = datetime(2024, 5, 6, 13, 20, 0)
    photo = make_jpeg(tmp_path / "a.jpg", moment)
    assert read_exif_date(photo) == moment
    capture = get_capture_date(photo)
    assert capture.moment == moment
    assert capture.source == "exif"
    assert capture.date_label == "2024-05-06"


def test_mtime_fallback_is_labelled(tmp_path):
    moment = datetime(2021, 2, 3, 4, 5, 6)
    photo = make_file(tmp_path / "a.jpg", b"not really a jpeg", moment)
    capture = get_capture_date(photo)
    assert capture.source == "mtime"
    assert capture.moment == moment


def test_exif_wins_over_a_different_mtime(tmp_path):
    import os

    photo = make_jpeg(tmp_path / "a.jpg", datetime(2020, 1, 2, 3, 4, 5))
    newer = datetime(2025, 9, 9, 9, 9, 9).timestamp()
    os.utime(photo, (newer, newer))
    capture = get_capture_date(photo)
    assert capture.source == "exif"
    assert capture.moment.year == 2020


def test_read_exif_date_of_text_file_is_none(tmp_path):
    photo = make_file(tmp_path / "a.jpg", b"plain text, no image here")
    assert read_exif_date(photo) is None
