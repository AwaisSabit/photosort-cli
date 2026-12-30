"""Applying a plan, the undo manifest, and reversing a run safely."""

import json
from datetime import datetime

import pytest

from photosort.apply import apply_plan
from photosort.manifest import read_manifest, unique_manifest_path, write_manifest
from photosort.planner import build_plan
from photosort.undo import undo_manifest
from tests.conftest import make_file


def _two_photo_plan(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    make_file(source / "b.jpg", b"beta", datetime(2023, 11, 2))
    return source, dest, build_plan(source, dest)


def test_apply_copies_by_default_and_keeps_originals(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    result = apply_plan(plan)
    assert result.ok
    assert result.action == "copy"
    assert len(result.applied) == 2
    assert (source / "a.jpg").exists()
    assert (dest / "2024" / "2024-05-06" / "a.jpg").read_bytes() == b"alpha"
    assert (dest / "2023" / "2023-11-02" / "b.jpg").read_bytes() == b"beta"


def test_apply_move_removes_originals(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    result = apply_plan(plan, move=True)
    assert result.action == "move"
    assert not (source / "a.jpg").exists()
    assert (dest / "2024" / "2024-05-06" / "a.jpg").exists()


def test_apply_writes_manifest_with_hashes(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    result = apply_plan(plan)
    assert result.manifest_path is not None
    assert result.manifest_path.parent == dest
    payload = read_manifest(result.manifest_path)
    assert payload["action"] == "copy"
    assert len(payload["entries"]) == 2
    entry = payload["entries"][0]
    assert len(entry["sha256"]) == 64
    assert entry["date_source"] == "mtime"
    assert entry["undone"] is False


def test_apply_never_overwrites_a_new_destination(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    clash = dest / "2024" / "2024-05-06" / "a.jpg"
    make_file(clash, b"someone else")
    result = apply_plan(plan)
    assert not result.ok
    assert clash.read_bytes() == b"someone else"
    assert len(result.applied) == 1


def test_apply_with_nothing_planned_still_writes_manifest(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "notes.txt", b"text")
    result = apply_plan(build_plan(source, dest))
    assert result.applied == []
    assert result.manifest_path.exists()
    assert read_manifest(result.manifest_path)["entries"] == []


def test_manifest_path_is_unique_per_run(tmp_path):
    first = unique_manifest_path(tmp_path)
    make_file(first, b"{}")
    second = unique_manifest_path(tmp_path)
    assert first != second


def test_write_manifest_refuses_to_overwrite(tmp_path):
    path = tmp_path / "manifest.json"
    write_manifest(
        path, action="copy", source_root="a", destination_root="b", entries=[]
    )
    with pytest.raises(FileExistsError):
        write_manifest(
            path, action="copy", source_root="a", destination_root="b", entries=[]
        )


def test_read_manifest_rejects_bad_files(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(FileNotFoundError):
        read_manifest(missing)
    broken = make_file(tmp_path / "broken.json", b"{not json")
    with pytest.raises(ValueError):
        read_manifest(broken)
    wrong_version = tmp_path / "v99.json"
    wrong_version.write_text(json.dumps({"version": 99, "entries": []}))
    with pytest.raises(ValueError):
        read_manifest(wrong_version)


def test_undo_copy_removes_copies_and_keeps_originals(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan)
    result = undo_manifest(applied.manifest_path)
    assert result.ok
    assert result.reversed_count == 2
    assert not (dest / "2024" / "2024-05-06" / "a.jpg").exists()
    assert (source / "a.jpg").read_bytes() == b"alpha"
    payload = read_manifest(applied.manifest_path)
    assert "undone_at" in payload


def test_undo_move_restores_original_paths(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan, move=True)
    result = undo_manifest(applied.manifest_path)
    assert result.ok
    assert (source / "a.jpg").read_bytes() == b"alpha"
    assert (source / "b.jpg").read_bytes() == b"beta"
    assert not (dest / "2024").exists()  # empty date folders pruned


def test_undo_twice_is_a_safe_no_op(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan)
    undo_manifest(applied.manifest_path)
    again = undo_manifest(applied.manifest_path)
    assert again.ok
    assert again.reversed_count == 0
    assert again.already_undone == 2


def test_undo_refuses_to_delete_an_edited_copy(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan)
    edited = dest / "2024" / "2024-05-06" / "a.jpg"
    edited.write_bytes(b"edited after organising")
    result = undo_manifest(applied.manifest_path)
    assert not result.ok
    assert edited.read_bytes() == b"edited after organising"
    assert result.reversed_count == 1  # the untouched copy still reversed


def test_undo_move_refuses_to_overwrite_reoccupied_source(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan, move=True)
    make_file(source / "a.jpg", b"a new file took this name")
    result = undo_manifest(applied.manifest_path)
    assert not result.ok
    assert (source / "a.jpg").read_bytes() == b"a new file took this name"
    assert (dest / "2024" / "2024-05-06" / "a.jpg").exists()


def test_undo_reports_missing_destination(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    applied = apply_plan(plan)
    (dest / "2024" / "2024-05-06" / "a.jpg").unlink()
    result = undo_manifest(applied.manifest_path)
    assert not result.ok
    assert any("missing" in error for error in result.errors)


def test_second_apply_run_finds_duplicates_not_copies(tmp_path):
    source, dest, plan = _two_photo_plan(tmp_path)
    apply_plan(plan)
    second_plan = build_plan(source, dest)
    assert len(second_plan.planned_items) == 0
    assert len(second_plan.duplicate_items) == 2
