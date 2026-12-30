"""Summary numbers, report export, config files and size parsing."""

import csv
import json
from datetime import datetime

import pytest

from photosort.config import (
    PhotoSortConfig,
    config_from_dict,
    load_config,
    normalize_extensions,
    parse_size,
)
from photosort.exporters import export_csv, export_json, plan_rows
from photosort.formatting import format_plan, format_summary, human_bytes
from photosort.planner import build_plan
from photosort.reports import summarize
from tests.conftest import make_file


def _sample_plan(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "out"
    make_file(source / "a.jpg", b"alpha", datetime(2024, 5, 6))
    make_file(source / "b.jpg", b"beta", datetime(2024, 5, 20))
    make_file(source / "c.jpg", b"alpha", datetime(2024, 5, 6))  # duplicate of a
    make_file(source / "d.jpg", b"delta", datetime(2022, 12, 25))
    make_file(source / "notes.txt", b"text")
    return build_plan(source, dest)


def test_summary_headline_counts(tmp_path):
    summary = summarize(_sample_plan(tmp_path))
    assert summary["files_scanned"] == 5
    assert summary["photo_files"] == 4
    assert summary["planned"] == 3
    assert summary["duplicates"] == 1
    assert summary["skipped"] == 1
    assert summary["errors"] == 0


def test_summary_by_year_and_month(tmp_path):
    summary = summarize(_sample_plan(tmp_path))
    assert summary["by_year"] == {"2022": 1, "2024": 2}
    assert summary["by_month"] == {"2022-12": 1, "2024-05": 2}


def test_summary_date_range_and_sources(tmp_path):
    summary = summarize(_sample_plan(tmp_path))
    assert summary["date_range"] == {"earliest": "2022-12-25", "latest": "2024-05-20"}
    assert summary["date_sources"] == {"mtime": 4}


def test_summary_of_empty_plan(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    summary = summarize(build_plan(source, tmp_path / "out"))
    assert summary["planned"] == 0
    assert summary["date_range"] == {"earliest": None, "latest": None}
    assert summary["by_year"] == {}


def test_export_json_contains_summary_and_items(tmp_path):
    plan = _sample_plan(tmp_path)
    target = export_json(plan, tmp_path / "reports" / "report.json")
    payload = json.loads(target.read_text())
    assert payload["summary"]["planned"] == 3
    assert len(payload["items"]) == 5
    statuses = sorted(item["status"] for item in payload["items"])
    assert statuses == ["duplicate", "planned", "planned", "planned", "skipped"]


def test_export_csv_rows_and_header(tmp_path):
    plan = _sample_plan(tmp_path)
    target = export_csv(plan, tmp_path / "report.csv")
    with target.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5
    assert rows[0]["source"]
    duplicate = [row for row in rows if row["status"] == "duplicate"][0]
    assert duplicate["duplicate_of"].endswith("a.jpg")
    assert duplicate["destination"] == ""


def test_plan_rows_include_skipped_reason(tmp_path):
    rows = plan_rows(_sample_plan(tmp_path))
    skipped = [row for row in rows if row["status"] == "skipped"][0]
    assert "not a photo extension" in skipped["reason"]


def test_format_summary_mentions_dry_run_safety(tmp_path):
    text = format_summary(_sample_plan(tmp_path), dry_run=True)
    assert "Scanned: 5" in text
    assert "Planned: 3" in text
    assert "Dry run: nothing was copied" in text
    assert "2022-12-25 to 2024-05-20" in text


def test_format_plan_shows_destinations_and_duplicates(tmp_path):
    text = format_plan(_sample_plan(tmp_path))
    assert "->" in text
    assert "duplicate of" in text
    assert "[mtime]" in text


@pytest.mark.parametrize(
    "size,expected",
    [(0, "0 B"), (812, "812 B"), (1500, "1.5 KB"), (2_400_000, "2.4 MB")],
)
def test_human_bytes(size, expected):
    assert human_bytes(size) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (2048, 2048),
        ("2048", 2048),
        ("50KB", 50_000),
        ("2MiB", 2 * 1024 * 1024),
        ("1.5MB", 1_500_000),
        ("0", 0),
    ],
)
def test_parse_size(value, expected):
    assert parse_size(value) == expected


@pytest.mark.parametrize("value", ["abc", "-5", "10XB", ""])
def test_parse_size_rejects_garbage(value):
    with pytest.raises(ValueError):
        parse_size(value)


def test_normalize_extensions_spellings():
    assert normalize_extensions("jpg, .PNG ,jpeg") == {".jpg", ".png", ".jpeg"}
    assert normalize_extensions(["JPG", ".png"]) == {".jpg", ".png"}
    assert normalize_extensions(None) == set()


def test_config_defaults_and_validation():
    config = PhotoSortConfig()
    assert config.layout == "year-date"
    assert config.recursive is True
    assert ".jpg" in config.effective_include_extensions
    with pytest.raises(ValueError):
        PhotoSortConfig(layout="by-colour")
    with pytest.raises(ValueError):
        PhotoSortConfig(duplicate_policy="delete")


def test_config_from_dict_aliases():
    config = config_from_dict(
        {"layout": "year-month", "include": [".jpg"], "min_size": "10KB"}
    )
    assert config.layout == "year-month"
    assert config.include_extensions == {".jpg"}
    assert config.min_size == 10_000


def test_config_from_dict_rejects_unknown_keys():
    with pytest.raises(ValueError, match="unknown config keys"):
        config_from_dict({"layot": "year-date"})


def test_load_config_json_and_toml(tmp_path):
    json_path = tmp_path / "config.json"
    json_path.write_text(json.dumps({"recursive": False, "exclude": [".gif"]}))
    config = load_config(json_path)
    assert config.recursive is False
    assert config.exclude_extensions == {".gif"}

    toml_path = tmp_path / "config.toml"
    toml_path.write_text('layout = "year-month"\nduplicate_policy = "rename"\n')
    config = load_config(toml_path)
    assert config.layout == "year-month"
    assert config.duplicate_policy == "rename"


def test_load_config_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "missing.json")
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("layout: year-date\n")
    with pytest.raises(ValueError):
        load_config(yaml_path)
