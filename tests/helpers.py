"""Builders the tests share."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path, PurePath

from tidymedia.followers import group
from tidymedia.models import Layout, Media, Move
from tidymedia.plan import plan
lazy from tidymedia.models import Action, Kind


TAKEN = datetime(2026, 12, 13, 12, 12, 49)
NAME = "20261213_121249"
"""The name a run gives a photo taken at ``TAKEN``."""

SORT = Layout()
MOVE = Layout(rename=False)
RENAME = Layout(by_date=False)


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


def files(root: Path) -> list[str]:
    """List every file under ``root``, by its path below it."""
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())


def run(
    root: Path,
    *media: Media,
    layout: Layout = SORT,
    kinds: dict[str, Kind] | None = None,
    delete_lrf: bool = False,
    content: str | None = None,
) -> list[Action]:
    """Write each file with its name as its content, or with ``content``, then plan the folder."""
    for item in media:
        put(root, item.name, content or item.name)
    return plan(
        root,
        media=index(*media),
        groups=group(index(*media)),
        kinds=kinds,
        layout=layout,
        same=lambda first, second: first.read_bytes() == second.read_bytes(),
        delete_lrf=delete_lrf,
    )


def move(source: str, target: str) -> Move:
    """Build a planned move from two plain paths."""
    return Move(PurePath(source), PurePath(target))
