from pathlib import Path

import pytest

from src.utils.version_history import VersionChange, is_bot_patch, read_bot_version, record_versions


def test_bot_version_comes_from_the_project_file(tmp_path: Path):
    file = tmp_path / "pyproject.toml"
    file.write_text('[project]\nname = "discord_bot"\nversion = "1.2.3"\n')

    assert read_bot_version(file) == "1.2.3"


@pytest.mark.parametrize("name, old, new, expected", [
    ("Bot", "0.6.0", "0.6.1", True),
    ("Bot", "0.6.1", "0.7.0", False),
    ("Bot", "0.6.1", "1.6.1", False),
    ("yt-dlp", "2026.12.12", "2026.12.20", False),
])
def test_only_the_last_number_of_the_bot_is_a_patch(name, old, new, expected):
    assert is_bot_patch(VersionChange(name, old, new)) == expected


def test_first_start_reports_nothing(tmp_path: Path):
    assert record_versions({"yt-dlp": "1"}, tmp_path / "data" / "versions.json") == []


def test_same_version_reports_nothing(tmp_path: Path):
    file = tmp_path / "versions.json"
    record_versions({"yt-dlp": "1"}, file)

    assert record_versions({"yt-dlp": "1"}, file) == []


def test_new_version_is_reported_once(tmp_path: Path):
    file = tmp_path / "versions.json"
    record_versions({"yt-dlp": "1"}, file)

    assert record_versions({"yt-dlp": "2"}, file) == [VersionChange("yt-dlp", old="1", new="2")]
    assert record_versions({"yt-dlp": "2"}, file) == []


def test_only_the_changed_program_is_reported(tmp_path: Path):
    file = tmp_path / "versions.json"
    record_versions({"yt-dlp": "1", "other": "5"}, file)

    assert record_versions({"yt-dlp": "2", "other": "5"}, file) == [VersionChange("yt-dlp", old="1", new="2")]


def test_a_program_seen_for_the_first_time_is_not_reported(tmp_path: Path):
    file = tmp_path / "versions.json"
    record_versions({"yt-dlp": "1"}, file)

    assert record_versions({"yt-dlp": "1", "other": "5"}, file) == []
    assert record_versions({"yt-dlp": "1", "other": "6"}, file) == [VersionChange("other", old="5", new="6")]


def test_a_broken_file_is_replaced(tmp_path: Path):
    file = tmp_path / "versions.json"
    file.write_text('{"yt-dlp": ')

    assert record_versions({"yt-dlp": "1"}, file) == []
    assert record_versions({"yt-dlp": "2"}, file) == [VersionChange("yt-dlp", old="1", new="2")]
