"""The typed values the rest of the package passes around."""

from dataclasses import dataclass
from pathlib import PurePath
lazy from datetime import datetime


@dataclass(frozen=True, slots=True)
class Media:
    """One file in the folder being sorted, with the tags that decide where it goes."""

    name: str
    """The file name, with no directory."""

    make: str | None = None
    software: str | None = None
    user_comment: str | None = None
    """An iPhone screenshot says ``Screenshot`` here."""

    content_id: str | None = None
    """Apple's ``ContentIdentifier``, which a Live Photo's still and its video share."""

    taken: datetime | None = None
    """When it was taken, on the clock of the place where it was taken if the tags say."""

    subsec: str = ""
    """``SubSecTimeOriginal``, which orders two photos taken in the same second."""

    size: str | None = None
    """``ImageSize`` as ``WIDTHxHEIGHT``."""

    @property
    def stem(self) -> str:
        """The name without its extension."""
        return PurePath(self.name).stem
