"""
Tell the files of an iPhone import apart.

Image Capture copies everything on an iPhone into one folder: the camera's photos, screenshots,
pictures saved from other apps, and the copies the Canon and Insta360 apps put there to share. Each
kind goes to a folder of its own.
"""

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
