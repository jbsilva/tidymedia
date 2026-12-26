"""The name and the folder a file gets."""

from datetime import datetime
from pathlib import PurePath

import pytest
from helpers import photo

from tidymedia.models import Media
from tidymedia.naming import date_folder, new_stem, numbered, split_number, split_tag


def test_a_dated_file_is_named_for_its_date() -> None:
    """The date reads in order, so the names sort in the order the photos were taken."""
    assert new_stem(photo("IMG_0182.HEIC", datetime(2026, 12, 13, 12, 12, 49))) == "20261213_121249"


def test_a_file_without_a_date_gets_its_size_added() -> None:
    """Two pictures saved with the same name stay apart."""
    assert new_stem(Media("saved.JPG", size="3664x2748")) == "saved-3664x2748"


@pytest.mark.parametrize("number", ["", "-001", "-1000"])
def test_a_second_run_does_not_add_the_size_again(number: str) -> None:
    """The size an earlier run added is found, before a copy number too."""
    assert new_stem(Media(f"saved-3664x2748{number}.jpg", size="3664x2748")) == "saved-3664x2748"


@pytest.mark.parametrize("stem", ["page-002", "banner-16x9", "banner-16x9-002", "a-13664x2748"])
def test_a_number_or_another_size_in_the_name_is_the_file_s_own(stem: str) -> None:
    """A run adds only the file's own size, and a copy number only after that."""
    assert new_stem(Media(f"{stem}.png", size="3664x2748")) == f"{stem}-3664x2748"


def test_a_file_with_neither_date_nor_size_keeps_its_name() -> None:
    """A .AAE, a .SRT or a text file has nothing to be named for."""
    assert new_stem(Media("notes.txt")) is None


def test_a_dated_file_goes_under_year_and_month() -> None:
    """Months have two digits, so the folders sort."""
    assert date_folder(photo("a.HEIC", datetime(2026, 3, 1))) == PurePath("2026", "03")


def test_a_file_without_a_date_has_no_folder() -> None:
    """It stays where it is."""
    assert date_folder(Media("a.PNG")) is None


@pytest.mark.parametrize(
    ("number", "stem"), [(0, "x"), (1, "x-001"), (12, "x-012"), (1000, "x-1000")]
)
def test_copy_numbers_follow_exiftool(number: int, stem: str) -> None:
    """The first file has no number, so a lone photo's name has none."""
    assert numbered("x", number) == stem
    assert split_number(stem) == ("x", number)


@pytest.mark.parametrize("stem", ["x-01", "-001", "x_001"])
def test_a_name_without_a_copy_number_is_kept_whole(stem: str) -> None:
    """Three digits after a dash make a copy number, and only behind a name."""
    assert split_number(stem) == (stem, 0)


@pytest.mark.parametrize(
    "stem", ["20261213_121249", "20261213_121249-001", "saved-10x10", "saved-10x10-002"]
)
@pytest.mark.parametrize("tag", ["_E", "_O"])
def test_a_tag_comes_off_a_name_that_a_run_gave(stem: str, tag: str) -> None:
    """A run adds the tag last, after a copy number, and in capitals."""
    assert split_tag(f"{stem}{tag}") == (stem, tag)
    assert split_tag(f"{stem}{tag.lower()}") == (stem, tag)


@pytest.mark.parametrize("stem", ["trip_E", "20261213_E", "saved-10x_O", "20261213_121249"])
def test_a_tag_at_the_end_of_another_name_is_part_of_it(stem: str) -> None:
    """A photo named trip_E by hand is a photo of its own."""
    assert split_tag(stem) == (stem, "")
