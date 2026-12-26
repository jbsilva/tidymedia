"""
Everything that runs exiftool.

One call reads the tags of every file in the folder, so the rest of the package plans with no
process of its own. ``QuickTimeUTC`` makes exiftool read a video's ``CreateDate`` as UTC and give
local time, which is what a camera's photos carry, so a photo and a video of the same moment sort
together.
"""

import json
import re
import subprocess  # nosec B404  # exiftool is the one program this package runs
from datetime import datetime
from pathlib import PurePath
lazy from collections.abc import Iterable
lazy from pathlib import Path

from tidymedia.errors import ExiftoolError
from tidymedia.followers import SIDECARS
from tidymedia.models import Media


DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"
DATES = ("DateTimeOriginal", "CreationDate", "CreateDate")
"""
The tags that date a file, the best first.

An iPhone writes a video's ``CreationDate`` with the time zone it was in, so a video from a trip
sorts with the photos of the same moment. ``CreateDate`` is UTC, and gives the time at home.
"""

TAGS = (
    "Make",
    "Software",
    "UserComment",
    "ContentIdentifier",
    *DATES,
    "SubSecTimeOriginal",
    "ImageSize",
)
_SIZE = re.compile(r"\d+x\d+")
_MISSING = "exiftool is not installed, or it is not on PATH"


def read(directory: Path, names: Iterable[str]) -> dict[str, Media]:
    """
    Read the tags of the named files in ``directory``.

    A name exiftool cannot read still gets a ``Media``, with no tags, so it can follow a photo. So
    does a sidecar: an .XMP has the date of its photo and an .LRF that of its clip, and on that date
    it could land beside another one.
    """
    names = list(names)
    listed = [f"./{name}" for name in names if _listable(name) and not _is_sidecar(name)]
    options = ["-api", "QuickTimeUTC", "-d", DATE_FORMAT, *(f"-{tag}" for tag in TAGS)]
    found = parse(_run(directory, options, listed)) if listed else {}
    return {name: found.get(name, Media(name)) for name in names}


def _is_sidecar(name: str) -> bool:
    return PurePath(name).suffix.lower() in SIDECARS


def _listable(name: str) -> bool:
    """
    Tell whether ``name`` fits on one line of an argument file, in UTF-8.

    exiftool reads one argument per line there, so the rest of a name after a line break would be
    read as options. The ``./`` in front keeps a name that starts with ``-`` a name. On Linux a name
    can hold bytes that are not UTF-8, which Python cannot write to exiftool.
    """
    if "\n" in name or "\r" in name:
        return False
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def parse(text: str) -> dict[str, Media]:
    """Turn exiftool's ``-json`` output into a ``Media`` per file name."""
    media = (_media(entry) for entry in _entries(text))
    return {item.name: item for item in media}


def _run(directory: Path, options: list[str], names: list[str]) -> str:
    argv = ["exiftool", "-json", "-q", "-q", "-charset", "filename=utf8", *options, "-@", "-"]
    try:
        result = subprocess.run(  # noqa: S603  # nosec B603 B607  # fixed argv, no shell, exiftool from PATH
            argv,
            cwd=directory,
            input="\n".join(names),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except FileNotFoundError as error:
        raise ExiftoolError(_MISSING) from error
    # exiftool exits 1 when one file of many fails, and still prints the rest.
    if result.returncode and not result.stdout.strip():
        raise ExiftoolError(result.stderr.strip() or f"exiftool exited {result.returncode}")
    return result.stdout


def _entries(text: str) -> list[dict[str, object]]:
    """Read exiftool's ``-json`` output: nothing at all means no file."""
    if not text.strip():
        return []
    try:
        entries = json.loads(text)
    except json.JSONDecodeError as error:
        msg = f"exiftool printed something that is not JSON: {text[:80]!r}"
        raise ExiftoolError(msg) from error
    # A wrapper can print JSON of another shape, which would fail later with no word on why.
    if not (isinstance(entries, list) and all(isinstance(each, dict) for each in entries)):
        msg = f"exiftool printed JSON that is not a list of files: {text[:80]!r}"
        raise ExiftoolError(msg)
    return entries


def _media(entry: dict[str, object]) -> Media:
    size = _text(entry.get("ImageSize"))
    return Media(
        name=str(entry["SourceFile"]).removeprefix("./"),
        make=_text(entry.get("Make")),
        software=_text(entry.get("Software")),
        user_comment=_text(entry.get("UserComment")),
        content_id=_text(entry.get("ContentIdentifier")),
        taken=next(filter(None, (_date(entry.get(tag)) for tag in DATES)), None),
        subsec=_text(entry.get("SubSecTimeOriginal")) or "",
        size=size if size and _SIZE.fullmatch(size) else None,
    )


def _text(value: object) -> str | None:
    """Read a tag as text: exiftool prints one like ``Software: 27.3`` as a JSON number."""
    if value is None:
        return None
    return str(value).strip() or None


def _date(value: object) -> datetime | None:
    """Read a date, or none: exiftool passes one it cannot format, ``0000:00:00``, unchanged."""
    try:
        return datetime.strptime(str(value), DATE_FORMAT)  # noqa: DTZ007 - local wall-clock time
    except ValueError:
        return None
