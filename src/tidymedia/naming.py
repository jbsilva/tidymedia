"""
The names a run gives, and how to read them back.

A file is named for the moment it was taken, ``YYYYMMDD_HHMMSS``, and filed under ``YYYY/MM``. A
file with no date keeps its name with its image size added, so two pictures saved from the web with
the same name stay apart. A copy number and a follower's tag come after that.

A second run reads these names again and must give each file the name it has. So each function that
adds a part stands beside the one that takes it off.
"""

import re
from pathlib import PurePath

lazy from tidymedia.models import Media


_NUMBERED = re.compile(r"(.+)-(\d{3,})", re.DOTALL)
_TAGGED = re.compile(r"((?:\d{8}_\d{6}|.+-\d+x\d+)(?:-\d{3,})?)(_[eoEO])", re.DOTALL)


def new_stem(media: Media) -> str | None:
    """
    Give the name a file gets, without its extension, or ``None`` to keep its own.

    An undated name that already ends in the file's own size, with a copy number or none, was given
    by a run and stays as it is. A number or another size at the end is the file's own, as in
    ``page-002.png`` or ``banner-16x9.png``.
    """
    if media.taken is not None:
        return f"{media.taken:%Y%m%d_%H%M%S}"
    if media.size is None:
        return None
    stem, _ = split_number(media.stem)
    return stem if stem.endswith(f"-{media.size}") else f"{media.stem}-{media.size}"


def date_folder(media: Media) -> PurePath | None:
    """Give the ``YYYY/MM`` folder of a dated file, or ``None`` for a file with no date."""
    if media.taken is None:
        return None
    return PurePath(f"{media.taken:%Y}", f"{media.taken:%m}")


def numbered(stem: str, number: int) -> str:
    """Add a copy number the way exiftool's ``%-03c`` does: nothing for the first, then ``-001``."""
    return f"{stem}-{number:03d}" if number else stem


def split_number(stem: str) -> tuple[str, int]:
    """Take a copy number off a name, or give the name with ``0`` when it carries none."""
    match = _NUMBERED.fullmatch(stem)
    return (match[1], int(match[2])) if match else (stem, 0)


def split_tag(stem: str) -> tuple[str, str]:
    """
    Take a follower's tag, ``_E`` or ``_O`` in either case, off a name that a run gave.

    The tag is empty for any other name: ``trip_E`` is a photo of its own.
    """
    match = _TAGGED.fullmatch(stem)
    return (match[1], match[2].upper()) if match else (stem, "")
