"""Notice when a program has a different version than the last time the bot started."""

import json
import logging
import tomllib
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

# compose.yml keeps the data folder on the host, so this file survives a rebuild of the container
VERSIONS_FILE = Path("data/versions.json")
PROJECT_FILE = Path("pyproject.toml")

BOT_NAME = "Bot"


@dataclass(frozen=True)
class VersionChange:
    name: str
    old: str
    new: str


def read_bot_version(file: Path = PROJECT_FILE) -> str:
    """The bot's own version, which is only written in pyproject.toml."""
    return tomllib.loads(file.read_text(encoding="utf-8"))["project"]["version"]


def is_bot_patch(change: VersionChange) -> bool:
    """Whether only the last number of the bot's version changed, as for a small fix: 0.6.0 to 0.6.1.

    Always False for other programs. yt-dlp uses dates, where the last number says nothing about size.
    """
    return change.name == BOT_NAME and change.old.split(".")[:2] == change.new.split(".")[:2]


def record_versions(current: dict[str, str], file: Path = VERSIONS_FILE) -> list[VersionChange]:
    """Save the current versions, and return those that differ from the ones saved before.

    current maps a program's name to its version. A program seen for the first time is saved, but
    is not a change.
    """
    saved = _read_versions(file)
    if saved == current:
        return []

    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(current, indent=2), encoding="utf-8")

    return [
        VersionChange(name, saved[name], version)
        for name, version in current.items()
        if name in saved and saved[name] != version
    ]


def _read_versions(file: Path) -> dict[str, str]:
    try:
        versions = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError as error:  # not valid JSON, for example after a power cut while it was written
        logger.warning("Reading %s failed, starting over: %s", file, error)
        return {}

    return versions if isinstance(versions, dict) else {}
