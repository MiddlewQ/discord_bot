from pathlib import Path

from src.utils.version_history import VersionChange, record_versions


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
