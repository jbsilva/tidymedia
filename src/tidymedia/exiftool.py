"""
Everything that runs exiftool.

One call reads the tags of every file in the folder, so the rest of the package plans with no
process of its own. ``QuickTimeUTC`` makes exiftool read a video's ``CreateDate`` as UTC and give
local time, which is what a camera's photos carry, so a photo and a video of the same moment sort
together.

Comparing two files needs their image data hashed. One more exiftool does that for the whole run: it
stays open and answers each request in turn.
"""

import filecmp
import json
import re
import subprocess  # nosec B404  # exiftool is the one program this package runs
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePath
from typing import Self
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
ATTACHED = ("MotionPhotoVideo", "EmbeddedVideoFile", "Trailer")
"""
What a photo can carry beside its image, such as the video of an Android motion photo.

The hash leaves it out. exiftool gives its size, which is enough to tell two versions of one photo
apart. ``Trailer`` is all that follows the image in a JPEG, even when no tag mentions a video.
"""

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


@dataclass(slots=True)
class Hasher:
    """
    Hash the image data of files, leaving their metadata out, with one exiftool for the run.

    An image tagger or Lightroom often writes into the copy that was there first, so a hash of the
    whole file would call two copies of one photo different. Each hash is kept for the run, which
    moves no file before it ends.
    """

    _process: subprocess.Popen[str] | None = None
    _hashes: dict[Path, str | None] = field(default_factory=dict)

    def __enter__(self) -> Self:
        """Start a run, with no exiftool until the first hash."""
        return self

    def __exit__(self, *_: object) -> None:
        """End the run, and exiftool with it."""
        self.close()

    def close(self) -> None:
        """Let exiftool finish, if it ever started."""
        if self._process is None:
            return
        # An exiftool that already stopped has closed its end of the pipe.
        with suppress(OSError):
            if self._process.stdin is not None:
                self._process.stdin.write("-stay_open\nFalse\n")
                self._process.stdin.close()
        self._process.wait()
        if self._process.stdout is not None:
            self._process.stdout.close()
        self._process = None

    def same(self, first: Path, second: Path) -> bool:
        """
        Tell whether two files hold the same image, and the same video beside it if there is one.

        Two hashes decide. Without image data, as in an .AAE, bytes do.
        """
        first_hash = self.image_hash(first)
        second_hash = None if first_hash is None else self.image_hash(second)
        if first_hash is not None and second_hash is not None:
            return first_hash == second_hash
        return filecmp.cmp(first, second, shallow=False)

    def image_hash(self, path: Path) -> str | None:
        """
        Hash the image data of ``path``, or give ``None`` for a file that has none.

        The size of a video or other data attached to the image follows the hash.
        """
        path = path.absolute()
        if path not in self._hashes:
            self._hashes[path] = self._ask(path) if _listable(str(path)) else None
        return self._hashes[path]

    def _ask(self, path: Path) -> str | None:
        process = self._process or self._start()
        if process.stdin is None or process.stdout is None:  # pragma: no cover - both are pipes
            msg = "exiftool has no pipes"
            raise ExiftoolError(msg)
        wanted = [f"-{tag}" for tag in ("ImageDataHash", *ATTACHED)]
        request = ["-json", "-charset", "filename=utf8", *wanted, str(path)]
        process.stdin.write("\n".join([*request, "-execute", ""]))
        process.stdin.flush()
        lines: list[str] = []
        # exiftool ends each answer with {ready}, and prints errors to the stderr this drops.
        while (line := process.stdout.readline()) != "{ready}\n":
            if not line:
                msg = f"exiftool stopped while it read {path}"
                raise ExiftoolError(msg)
            lines.append(line)
        entries = _entries("".join(lines))
        digest = _text(entries[0].get("ImageDataHash")) if entries else None
        if digest is None:
            return None
        attached = (_text(entries[0].get(tag)) for tag in ATTACHED)
        return " ".join([digest, *filter(None, attached)])

    def _start(self) -> subprocess.Popen[str]:
        argv = ["exiftool", "-stay_open", "True", "-@", "-"]
        try:
            self._process = subprocess.Popen(  # noqa: S603  # nosec B603 B607  # fixed argv, no shell, exiftool from PATH
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
            )
        except FileNotFoundError as error:
            raise ExiftoolError(_MISSING) from error
        return self._process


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
