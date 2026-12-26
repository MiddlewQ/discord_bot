"""Notice when a program has a different version than the last time the bot started."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

# compose.yml keeps the data folder on the host, so this file survives a rebuild of the container
VERSIONS_FILE = Path("data/versions.json")


@dataclass(frozen=True)
class VersionChange:
    name: str
    old: str
    new: str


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
