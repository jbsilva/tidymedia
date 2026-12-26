"""The typed values the rest of the package passes around."""

from dataclasses import dataclass
from enum import Enum
from pathlib import PurePath
lazy from datetime import datetime


class Kind(Enum):
    """What a file from an iPhone is, and the folder, under the one being sorted, it goes to."""

    CAMERA = "."
    """A photo or video from the iPhone's own camera."""

    APP_COPY = "camera-copies"
    """
    A copy the Canon or the Insta360 app put on the phone.

    The camera holds the original.
    """

    OTHER = "others"
    """Anything else: a picture saved from the web or from another app."""

    SCREENSHOT = "screenshots"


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


@dataclass(frozen=True, slots=True)
class Follower:
    """A file that moves with a photo."""

    name: str
    tag: str
    """
    What goes between the photo's name and the extension.

    ``_E`` for an edit, ``_O`` for the camera's adjustments, or empty. An .XMP named for the whole
    file adds its extension, as in ``_E.heic``.
    """


@dataclass(frozen=True, slots=True)
class Group:
    """A photo or a video, and the files that move with it."""

    master: str
    followers: tuple[Follower, ...] = ()
