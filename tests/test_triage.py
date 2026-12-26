"""Telling the files of an iPhone import apart."""

import pytest
from helpers import index, photo, screenshot

from tidymedia.models import Kind, Media
from tidymedia.triage import kinds, own_kind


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


def test_a_folder_without_an_apple_camera_file_is_not_an_iphone_import() -> None:
    """A camera card's Canon files stay where the date puts them, not in camera-copies."""
    files = index(Media("IMG_1234.CR3", make="Canon"), Media("notes.txt"))
    assert kinds(files, files) is None


def test_each_group_of_an_iphone_import_gets_its_kind() -> None:
    """A file with no tags at all is one of the others."""
    files = index(
        photo("IMG_0182.HEIC"),
        screenshot("IMG_0001.PNG"),
        Media("EBLB8799.JPG", make="Arashi Vision"),
        Media("BXRA6229.PNG"),
    )
    assert kinds(files, files) == {
        "IMG_0182.HEIC": Kind.CAMERA,
        "IMG_0001.PNG": Kind.SCREENSHOT,
        "EBLB8799.JPG": Kind.APP_COPY,
        "BXRA6229.PNG": Kind.OTHER,
    }


def test_a_file_without_tags_joins_the_app_copy_of_its_name() -> None:
    """The video of an Insta360 Live Photo carries nothing, but its still does, in any case."""
    files = index(
        photo("IMG_0182.HEIC"),
        Media("DMCP0155.JPG", make="Arashi Vision"),
        Media("dmcp0155.mov"),
    )
    assert kinds(files, files) == {
        "IMG_0182.HEIC": Kind.CAMERA,
        "DMCP0155.JPG": Kind.APP_COPY,
        "dmcp0155.mov": Kind.APP_COPY,
    }


@pytest.mark.parametrize(
    "namesakes",
    [
        [photo("IMG_0001.HEIC")],
        [photo("IMG_0001.HEIC"), Media("IMG_0001.JPG", make="Canon")],
        [photo("IMG_0002.HEIC"), screenshot("IMG_0001.PNG")],
    ],
)
def test_a_file_without_tags_is_otherwise_one_of_the_others(namesakes: list[Media]) -> None:
    """
    Nothing says that the iPhone's camera made it, whatever has its name.

    Once that photo is renamed, a second run would not find it and would move the file again.
    """
    files = index(*namesakes, Media("IMG_0001.GIF"))
    assert (kinds(files, files) or {})["IMG_0001.GIF"] == Kind.OTHER
