"""Planning: layouts, duplicates, collisions, and changing nothing."""

from datetime import datetime
from pathlib import Path

from photosort.collisions import destination_folder, unique_destination
from photosort.config import PhotoSortConfig
from photosort.duplicates import duplicate_originals, find_duplicate_groups
from photosort.hashing import hash_files, sha256_file
from photosort.planner import build_plan
from tests.conftest import make_file


def test_destination_folder_year_date_layout(tmp_path):
    folder = destination_folder(tmp_path, datetime(2024, 5, 6), "year-date")
    assert folder == tmp_path / "2024" / "2024-05-06"


def test_destination_folder_year_month_layout(tmp_path):
    folder = destination_folder(tmp_path, datetime(2024, 5, 6), "year-month")
    assert folder == tmp_path / "2024" / "05"


def test_unique_destination_renames_on_disk_collision(tmp_path):
    existing = make_file(tmp_path / "photo.jpg", b"old")
    assert unique_destination(existing) == tmp_path / "photo_1.jpg"
    make_file(tmp_path / "photo_1.jpg", b"older")
    assert unique_destination(existing) == tmp_path / "photo_2.jpg"


def test_unique_destination_renames_on_planned_collision(tmp_path):
    wanted = tmp_path / "photo.jpg"
    assert unique_destination(wanted, {str(wanted)}) == tmp_path / "photo_1.jpg"
    assert unique_destination(wanted, set()) == wanted


def test_sha256_matches_known_digest(tmp_path):
    photo = make_file(tmp_path / "a.jpg", b"abc")
    assert sha256_file(photo) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_hash_files_collects_errors(tmp_path):
    photo = make_file(tmp_path / "a.jpg", b"a")
    hashes, errors = hash_files([photo, tmp_path / "missing.jpg"])
    assert photo in hashes
    assert tmp_path / "missing.jpg" in errors


def test_duplicate_groups_and_originals(tmp_path):
    a = make_file(tmp_path / "a.jpg", b"same")
    b = make_file(tmp_path / "b.jpg", b"same")
    c = make_file(tmp_path / "c.jpg", b"different")
    hashes, _ = hash_files([a, b, c])
    groups = find_duplicate_groups(hashes)
    assert len(groups) == 1
    assert groups[0].original == a
    assert groups[0].duplicates == (b,)
    assert duplicate_originals(hashes) == {b: a}


def test_plan_places_files_by_capture_date(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"a", datetime(2024, 5, 6, 10, 0))
    make_file(source / "b.jpg", b"b", datetime(2023, 11, 2, 10, 0))
    plan = build_plan(source, dest)
    destinations = sorted(str(item.destination) for item in plan.planned_items)
    assert destinations == [
        str(dest / "2023" / "2023-11-02" / "b.jpg"),
        str(dest / "2024" / "2024-05-06" / "a.jpg"),
    ]


def test_plan_year_month_layout(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"a", datetime(2024, 5, 6))
    plan = build_plan(source, dest, config=PhotoSortConfig(layout="year-month"))
    assert plan.planned_items[0].destination == dest / "2024" / "05" / "a.jpg"


def test_planning_changes_nothing_on_disk(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"a", datetime(2024, 5, 6))
    build_plan(source, dest)
    assert not dest.exists()
    assert (source / "a.jpg").read_bytes() == b"a"


def test_duplicate_skip_policy_reports_and_skips(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"same", datetime(2024, 5, 6))
    make_file(source / "b.jpg", b"same", datetime(2024, 5, 6))
    plan = build_plan(source, dest)
    assert len(plan.planned_items) == 1
    assert len(plan.duplicate_items) == 1
    duplicate = plan.duplicate_items[0]
    assert duplicate.destination is None
    assert duplicate.duplicate_of == source / "a.jpg"


def test_duplicate_rename_policy_keeps_every_copy(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"same", datetime(2024, 5, 6))
    make_file(source / "b.jpg", b"same", datetime(2024, 5, 6))
    plan = build_plan(
        source, dest, config=PhotoSortConfig(duplicate_policy="rename")
    )
    assert len(plan.planned_items) == 2
    assert len(plan.duplicate_items) == 0
    names = sorted(item.destination.name for item in plan.planned_items)
    assert names == ["a.jpg", "b.jpg"]


def test_same_name_different_content_is_renamed_not_overwritten(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "one" / "photo.jpg", b"first", datetime(2024, 5, 6))
    make_file(source / "two" / "photo.jpg", b"second", datetime(2024, 5, 6))
    plan = build_plan(source, dest)
    names = sorted(item.destination.name for item in plan.planned_items)
    assert names == ["photo.jpg", "photo_1.jpg"]
    renamed = [i for i in plan.planned_items if i.destination.name == "photo_1.jpg"][0]
    assert "avoid overwriting" in renamed.reason


def test_existing_destination_with_different_content_is_renamed(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "photo.jpg", b"new", datetime(2024, 5, 6))
    make_file(dest / "2024" / "2024-05-06" / "photo.jpg", b"old")
    plan = build_plan(source, dest)
    assert plan.planned_items[0].destination.name == "photo_1.jpg"


def test_existing_identical_destination_is_duplicate(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "photo.jpg", b"same", datetime(2024, 5, 6))
    make_file(dest / "2024" / "2024-05-06" / "photo.jpg", b"same")
    plan = build_plan(source, dest)
    assert len(plan.planned_items) == 0
    assert len(plan.duplicate_items) == 1
    assert "already at destination" in plan.duplicate_items[0].reason


def test_file_already_in_its_date_folder_is_skipped(tmp_path):
    library = tmp_path / "library"
    make_file(library / "2024" / "2024-05-06" / "photo.jpg", b"a", datetime(2024, 5, 6))
    plan = build_plan(library, library)
    assert len(plan.planned_items) == 0
    assert len(plan.skipped_items) == 1
    assert plan.skipped_items[0].reason == "already in its date folder"


def test_plan_records_skipped_files_and_counts(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"a", datetime(2024, 5, 6))
    make_file(source / "notes.txt", b"text")
    plan = build_plan(source, dest)
    assert plan.scanned_count == 2
    assert len(plan.skipped) == 1


def test_plan_respects_min_size_and_exclude(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "small.jpg", b"x", datetime(2024, 5, 6))
    make_file(source / "anim.gif", b"x" * 5000, datetime(2024, 5, 6))
    make_file(source / "big.jpg", b"x" * 5000, datetime(2024, 5, 6))
    config = PhotoSortConfig(min_size=1000, exclude_extensions={".gif"})
    plan = build_plan(source, dest, config=config)
    assert [item.source.name for item in plan.planned_items] == ["big.jpg"]
    assert len(plan.skipped) == 2


def test_plan_item_carries_hash_size_and_date_source(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"hello", datetime(2024, 5, 6))
    item = build_plan(source, dest).planned_items[0]
    assert item.size_bytes == 5
    assert len(item.sha256) == 64
    assert item.capture.source == "mtime"
    assert isinstance(item.destination, Path)
