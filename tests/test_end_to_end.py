"""
The whole command against the real exiftool, on pictures the tests make.

Each picture is a tiny PNG with its own pixel, so no two hold the same image unless a test copies
one. exiftool writes the tags a camera would.
"""

import base64
import os
import shutil
import struct
import subprocess
import zlib
lazy from pathlib import Path

import pytest
from helpers import files

from tidymedia.main import app


_EXIFTOOL_MISSING = shutil.which("exiftool") is None
# CI sets this, so a runner without exiftool fails instead of skipping every test below.
_EXIFTOOL_REQUIRED = os.environ.get("TIDYMEDIA_REQUIRE_EXIFTOOL") == "1"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(_EXIFTOOL_MISSING and not _EXIFTOOL_REQUIRED, reason="needs exiftool"),
]


@pytest.fixture(autouse=True)
def _require_exiftool() -> None:
    """
    Fail each test here when exiftool is required and missing.

    A fixture, not a check at import, so ``-m "not integration"`` still deselects these tests.
    """
    if _EXIFTOOL_MISSING:
        pytest.fail("TIDYMEDIA_REQUIRE_EXIFTOOL=1 but no exiftool is on PATH")


# A JPEG of one pixel: a PNG has no place for the video of a motion photo.
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////"
    "////////////////////////////////////////////wAALCAABAAEBAREA/8QAFAABAAAAAAAA"
    "AAAAAAAAAAAAA//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AN//Z"
)


def png(path: Path, shade: int, **tags: str) -> None:
    """Write a one-pixel PNG of ``shade`` and give it ``tags`` with exiftool."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    pixels = zlib.compress(bytes([0, shade]))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    )
    if tags:
        argv = ["exiftool", "-q", "-overwrite_original", *(f"-{k}={v}" for k, v in tags.items())]
        subprocess.run([*argv, str(path)], check=True)  # noqa: S603 - fixed argv built here


def test_an_iphone_import_is_sorted_with_its_followers(tmp_path: Path) -> None:
    """Camera photos by date, the screenshot and the rest in their folders, edits beside them."""
    png(tmp_path / "IMG_0182.PNG", 1, Make="Apple", DateTimeOriginal="2026:12:13 12:12:49")
    png(tmp_path / "IMG_E0182.PNG", 2, Make="Apple", DateTimeOriginal="2026:12:13 12:12:49")
    (tmp_path / "IMG_O0182.AAE").write_text("<plist/>")
    shot = {"UserComment": "Screenshot", "DateTimeOriginal": "2026:12:11 12:23:28"}
    png(tmp_path / "IMG_0001.PNG", 3, **shot)
    png(tmp_path / "EBLB8799.PNG", 4, Make="Arashi Vision")
    png(tmp_path / "saved.PNG", 5)
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == [
        "2026/12/20261213_121249.png",
        "2026/12/20261213_121249_E.png",
        "2026/12/20261213_121249_O.aae",
        "camera-copies/EBLB8799.PNG",
        "others/saved-1x1.png",
        "screenshots/2026/12/20261211_122328.png",
    ]


def test_a_second_import_of_the_same_photo_is_dropped(tmp_path: Path) -> None:
    """The copy goes even though its tags differ: only the image counts."""
    png(tmp_path / "IMG_0182.PNG", 1, Make="Apple", DateTimeOriginal="2026:12:13 12:12:49")
    assert app([str(tmp_path)], result_action="return_value") == 0
    png(
        tmp_path / "IMG_0182.PNG",
        1,
        Make="Apple",
        DateTimeOriginal="2026:12:13 12:12:49",
        Artist="me",
    )
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == ["2026/12/20261213_121249.png"]


def test_a_motion_photo_is_no_copy_of_its_still(tmp_path: Path) -> None:
    """The two show one image, and only the motion photo holds the video after it."""
    date = "-DateTimeOriginal=2026:12:13 12:12:49"
    for name, video in [("still.jpg", b""), ("motion.jpg", b"the video")]:
        path = tmp_path / name
        path.write_bytes(JPEG)
        argv = ["exiftool", "-q", "-overwrite_original", date, str(path)]
        subprocess.run(argv, check=True)  # noqa: S603 - fixed argv built here
        path.write_bytes(path.read_bytes() + video)
        assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == ["2026/12/20261213_121249-001.jpg", "2026/12/20261213_121249.jpg"]
    (tmp_path / "again.jpg").write_bytes((tmp_path / files(tmp_path)[0]).read_bytes())
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == ["2026/12/20261213_121249-001.jpg", "2026/12/20261213_121249.jpg"]


def test_a_camera_card_keeps_its_canon_files_out_of_camera_copies(tmp_path: Path) -> None:
    """No Apple file, so no folder is an app's; a second run changes nothing."""
    png(tmp_path / "IMG_1234.PNG", 1, Make="Canon", DateTimeOriginal="2026:12:13 12:12:49")
    png(tmp_path / "IMG_1235.PNG", 2, Make="Canon", DateTimeOriginal="2026:12:13 12:12:49")
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == ["2026/12/20261213_121249-001.png", "2026/12/20261213_121249.png"]


def test_a_file_exiftool_cannot_read_stays_while_the_rest_are_sorted(tmp_path: Path) -> None:
    """Exiftool exits 1 for an empty file, and still prints the tags of every other file."""
    png(tmp_path / "IMG_0182.PNG", 1, Make="Canon", DateTimeOriginal="2026:12:13 12:12:49")
    (tmp_path / "broken.jpg").write_bytes(b"")
    assert app([str(tmp_path)], result_action="return_value") == 0
    assert files(tmp_path) == ["2026/12/20261213_121249.png", "broken.jpg"]
