"""End-to-end command line behaviour and the sample generator."""

import json
from datetime import datetime

import pytest

from photosort.cli import main
from photosort.samples import generate_samples
from tests.conftest import make_file


def test_sample_generator_creates_known_set(tmp_path):
    created = generate_samples(tmp_path / "samples")
    names = sorted(path.name for path in created)
    assert len(created) == 11
    assert "garden-lunch.jpg" in names
    assert "garden-lunch-copy.jpg" in names
    assert "notes.txt" in names
    assert (tmp_path / "samples" / "phone-backup" / "family-dinner.jpg").exists()


def test_sample_generator_refuses_non_empty_folder(tmp_path):
    folder = tmp_path / "samples"
    make_file(folder / "real-photo.jpg", b"real")
    with pytest.raises(FileExistsError):
        generate_samples(folder)
    created = generate_samples(folder, force=True)
    assert len(created) == 11


def test_cli_sample_then_dry_run_changes_nothing(tmp_path, capsys):
    source, dest = tmp_path / "samples", tmp_path / "out"
    assert main(["sample", str(source)]) == 0
    capsys.readouterr()
    assert main(["scan", str(source), "--dest", str(dest)]) == 0
    output = capsys.readouterr().out
    assert "Scanned: 11" in output
    assert "Planned: 9" in output
    assert "Duplicates: 1" in output
    assert "2022-12-25 to 2025-06-30" in output
    assert "Dry run" in output
    assert not dest.exists()


def test_cli_apply_then_undo_round_trip(tmp_path, capsys):
    source, dest = tmp_path / "samples", tmp_path / "out"
    assert main(["sample", str(source)]) == 0
    capsys.readouterr()
    assert main(["scan", str(source), "--dest", str(dest), "--apply"]) == 0
    output = capsys.readouterr().out
    assert "Copied: 9" in output
    manifests = list(dest.glob(".photosort-manifest*.json"))
    assert len(manifests) == 1
    organised = [p for p in dest.rglob("*.jpg")] + [p for p in dest.rglob("*.png")]
    assert len(organised) == 9

    assert main(["undo", str(manifests[0])]) == 0
    assert "Reversed: 9" in capsys.readouterr().out
    assert [p for p in dest.rglob("*.jpg")] == []
    # Originals were copied, so they are all still there.
    assert (source / "garden-lunch.jpg").exists()


def test_cli_move_apply_removes_originals(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    assert main(["scan", str(source), "--dest", str(dest), "--apply", "--move"]) == 0
    assert "Moved: 1" in capsys.readouterr().out
    assert not (source / "a.jpg").exists()
    assert (dest / "2024" / "2024-05-06" / "a.jpg").exists()


def test_cli_move_without_apply_is_still_a_dry_run(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    assert main(["scan", str(source), "--dest", str(dest), "--move"]) == 0
    assert "Dry run" in capsys.readouterr().out
    assert (source / "a.jpg").exists()
    assert not dest.exists()


def test_cli_missing_source_exit_code(tmp_path, capsys):
    code = main(["scan", str(tmp_path / "missing"), "--dest", str(tmp_path / "out")])
    assert code == 2
    assert "not found" in capsys.readouterr().err


def test_cli_missing_manifest_exit_code(tmp_path, capsys):
    assert main(["undo", str(tmp_path / "missing.json")]) == 2
    assert "error" in capsys.readouterr().err


def test_cli_bad_config_exit_code(tmp_path, capsys):
    source = tmp_path / "src"
    source.mkdir()
    code = main(
        [
            "scan",
            str(source),
            "--dest",
            str(tmp_path / "out"),
            "--config",
            str(tmp_path / "missing.json"),
        ]
    )
    assert code == 2


def test_cli_config_file_and_flag_override(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"layout": "year-month"}))
    code = main(
        ["scan", str(source), "--dest", str(dest), "--config", str(config_path)]
    )
    assert code == 0
    assert "2024/05/a.jpg" in capsys.readouterr().out.replace("\\", "/")
    code = main(
        [
            "scan",
            str(source),
            "--dest",
            str(dest),
            "--config",
            str(config_path),
            "--layout",
            "year-date",
        ]
    )
    assert code == 0
    assert "2024-05-06/a.jpg" in capsys.readouterr().out.replace("\\", "/")


def test_cli_filters_and_quiet(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"x" * 5000, datetime(2024, 5, 6))
    make_file(source / "b.png", b"x" * 5000, datetime(2024, 5, 6))
    make_file(source / "c.jpg", b"x", datetime(2024, 5, 6))
    code = main(
        [
            "scan",
            str(source),
            "--dest",
            str(dest),
            "--include",
            ".jpg",
            "--min-size",
            "1KB",
            "--quiet",
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "Planned: 1" in output
    assert "->" not in output  # quiet hides the file-by-file plan


def test_cli_report_exports(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    json_report = tmp_path / "report.json"
    csv_report = tmp_path / "report.csv"
    code = main(
        [
            "scan",
            str(source),
            "--dest",
            str(dest),
            "--report-json",
            str(json_report),
            "--report-csv",
            str(csv_report),
        ]
    )
    assert code == 0
    assert json.loads(json_report.read_text())["summary"]["planned"] == 1
    assert "a.jpg" in csv_report.read_text()
    assert not dest.exists()  # reports do not turn a dry run into an apply


def test_cli_no_recursive(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    make_file(source / "nested" / "b.jpg", b"beta", datetime(2024, 5, 6))
    assert main(["scan", str(source), "--dest", str(dest), "--no-recursive"]) == 0
    assert "Planned: 1" in capsys.readouterr().out


def test_cli_duplicate_policy_flag(tmp_path, capsys):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"same", datetime(2024, 5, 6))
    make_file(source / "b.jpg", b"same", datetime(2024, 5, 6))
    code = main(
        [
            "scan",
            str(source),
            "--dest",
            str(dest),
            "--duplicate-policy",
            "rename",
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "Planned: 2" in output
    assert "Duplicates: 0" in output


def test_cli_sample_refuses_non_empty_without_force(tmp_path, capsys):
    folder = tmp_path / "samples"
    make_file(folder / "real.jpg", b"real")
    assert main(["sample", str(folder)]) == 2
    assert "error" in capsys.readouterr().err
    assert main(["sample", str(folder), "--force"]) == 0
