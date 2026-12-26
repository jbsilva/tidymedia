"""Telling the files of an iPhone import apart."""

import pytest
from helpers import photo, screenshot

from tidymedia.models import Kind, Media
from tidymedia.triage import own_kind


@pytest.mark.parametrize(
    ("media", "kind"),
    [
        (photo("IMG_0182.HEIC"), Kind.CAMERA),
        (Media("IMG_0001.PNG", user_comment="Screenshot"), Kind.SCREENSHOT),
        (screenshot("IMG_E0289.JPG"), Kind.SCREENSHOT),
        (Media("IMG_1234.JPG", make="Canon"), Kind.APP_COPY),
        (Media("EBLB8799.JPG", make="Arashi Vision"), Kind.APP_COPY),
        (Media("GZHC5760.PNG", software="Insta360"), Kind.APP_COPY),
        (Media("BXRA6229.PNG"), None),
        (Media("IMG_0050.MOV", make="Google"), None),
    ],
)
def test_own_kind_reads_the_tags(media: Media, kind: Kind | None) -> None:
    """A screenshot says so, an app copy carries its camera's make, the iPhone says Apple."""
    assert own_kind(media) == kind
