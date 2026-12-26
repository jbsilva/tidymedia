"""
Tell the files of an iPhone import apart.

Image Capture copies everything on an iPhone into one folder: the camera's photos, screenshots,
pictures saved from other apps, and the copies the Canon and Insta360 apps put there to share. Each
kind goes to a folder of its own.
"""

from collections import defaultdict
from pathlib import PurePath
lazy from collections.abc import Iterable, Mapping

from tidymedia.models import Kind, Media


APP_MAKES = frozenset({"Canon", "Arashi Vision"})
"""
The makes the Canon and Insta360 apps leave in a copy.

Arashi Vision is Insta360's maker.
"""


def own_kind(media: Media) -> Kind | None:
    """Read the kind from the file's own tags, or ``None`` when they do not say."""
    if media.user_comment == "Screenshot":
        return Kind.SCREENSHOT
    if media.make in APP_MAKES or "Insta360" in (media.software or ""):
        return Kind.APP_COPY
    if media.make == "Apple":
        return Kind.CAMERA
    return None


def kinds(masters: Iterable[str], media: Mapping[str, Media]) -> dict[str, Kind] | None:
    """
    Give the kind of each group, by the name of its photo.

    ``None`` means the folder is not an iPhone import, because no file in it comes from an Apple
    camera, and is sorted as one lot. That keeps a camera card's Canon files out of camera-copies.

    A file whose tags do not say is one of the others, unless every file of its name that does say
    is an app's copy: the video of an Insta360 Live Photo carries no tags, and its still does. No
    such file is ever taken for the camera's, as its photo leaves the folder or is renamed, and the
    next run would sort the file as another kind.
    """
    own = {name: own_kind(media[name]) for name in masters}
    if Kind.CAMERA not in own.values():
        return None
    namesakes: defaultdict[str, set[Kind]] = defaultdict(set)
    for name, kind in own.items():
        if kind is not None:
            namesakes[_stem(name)].add(kind)
    return {
        name: kind or (Kind.APP_COPY if namesakes[_stem(name)] == {Kind.APP_COPY} else Kind.OTHER)
        for name, kind in own.items()
    }


def _stem(name: str) -> str:
    return PurePath(name).stem.casefold()
