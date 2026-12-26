"""Builders the tests share."""

from dataclasses import replace
from datetime import datetime
lazy from pathlib import Path

from tidymedia.models import Media


TAKEN = datetime(2026, 12, 13, 12, 12, 49)


def photo(name: str, taken: datetime | None = TAKEN, **tags: object) -> Media:
    """Build an iPhone camera photo, unless the tags say otherwise."""
    return replace(Media(name, make="Apple", taken=taken, size="4032x3024"), **tags)


def screenshot(name: str, **tags: object) -> Media:
    """Build an iPhone screenshot, which carries no make."""
    return replace(Media(name, user_comment="Screenshot", taken=TAKEN, size="1320x2868"), **tags)


def index(*media: Media) -> dict[str, Media]:
    """Key the files by name, as the reader hands them over."""
    return {item.name: item for item in media}


def put(root: Path, path: str, content: str) -> None:
    """Write a file that is there before the run, with the folders it is in."""
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(content)
