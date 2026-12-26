"""Which file is deleted as a copy, and which one is kept under a copy number."""

from datetime import datetime
lazy from pathlib import Path, PurePath

import pytest
from helpers import MOVE, NAME, RENAME, move, photo, put, run

from tidymedia.models import Drop, Keep, Kind, Media


MONTH = "2026/12"


def test_a_copy_of_a_file_already_there_is_dropped_with_its_followers(tmp_path: Path) -> None:
    """A repeated import: the photo and an identical sidecar go, a new sidecar joins the photo."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "IMG_0182.HEIC")
    put(tmp_path, f"{MONTH}/{NAME}_O.aae", "IMG_O0182.AAE")
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_O0182.AAE"), Media("IMG_0182.AAE"))
    assert actions == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/{NAME}.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}.aae"),
        Drop(PurePath("IMG_O0182.AAE"), f"a copy of {MONTH}/{NAME}_O.aae"),
    ]


@pytest.mark.parametrize("name", ["IMG_0182.HEIC", f"{NAME}.heic"])
def test_a_different_file_under_the_name_gets_a_copy_number(tmp_path: Path, name: str) -> None:
    """Two photos of the same second from two imports are both kept."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "another photo")
    assert run(tmp_path, photo(name)) == [move(name, f"{MONTH}/{NAME}-001.heic")]


def test_a_copy_found_under_a_copy_number_is_dropped(tmp_path: Path) -> None:
    """The plain name holds another photo, the numbered one holds this one."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "another photo")
    put(tmp_path, f"{MONTH}/{NAME}-001.heic", "IMG_0182.HEIC")
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/{NAME}-001.heic")
    ]


def test_without_renaming_a_taken_name_keeps_the_file_where_it_is(tmp_path: Path) -> None:
    """There is no copy number to add, so the file stays, and so do its followers."""
    put(tmp_path, f"{MONTH}/IMG_0182.HEIC", "another photo")
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), layout=MOVE)
    assert actions == [
        Keep(PurePath("IMG_0182.HEIC"), "not moved, 2026/12/IMG_0182.HEIC exists"),
        Keep(PurePath("IMG_0182.AAE"), "stays with IMG_0182.HEIC"),
    ]


def test_without_renaming_a_copy_goes_and_its_new_edits_join_the_copy(tmp_path: Path) -> None:
    """The date folder holds the photo, and its edits have a free name beside it."""
    put(tmp_path, f"{MONTH}/IMG_0182.HEIC", "IMG_0182.HEIC")
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), layout=MOVE)
    assert actions == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/IMG_0182.HEIC"),
        move("IMG_0182.AAE", f"{MONTH}/IMG_0182.AAE"),
    ]


# A copy whose followers differ


def test_a_copy_whose_edits_differ_keeps_its_edits(tmp_path: Path) -> None:
    """
    The image is in the date folder already, beside other edits, so the photo and its edits move on.

    Deleting the photo would leave its edits behind under its old name, where the next photo to take
    that name would adopt them.
    """
    put(tmp_path, f"{MONTH}/{NAME}.heic", "IMG_0182.HEIC")
    put(tmp_path, f"{MONTH}/{NAME}.aae", "other edits")
    assert run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE")) == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_without_renaming_a_copy_whose_edits_differ_stays(tmp_path: Path) -> None:
    """There is no copy number to move on to, so the photo stays, and its edits with it."""
    put(tmp_path, f"{MONTH}/IMG_0182.HEIC", "IMG_0182.HEIC")
    put(tmp_path, f"{MONTH}/IMG_0182.AAE", "other edits")
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), layout=MOVE)
    assert actions == [
        Keep(PurePath("IMG_0182.HEIC"), "not moved, 2026/12/IMG_0182.HEIC exists"),
        Keep(PurePath("IMG_0182.AAE"), "stays with IMG_0182.HEIC"),
    ]


# A gap in the copy numbers


@pytest.mark.parametrize("lower", [[], ["-001"]])
def test_a_copy_past_a_gap_in_the_copy_numbers_is_dropped(tmp_path: Path, lower: list[str]) -> None:
    """A copy number below the copy was deleted by hand, and others may still hold a photo."""
    for number in ["", *lower]:
        put(tmp_path, f"{MONTH}/{NAME}{number}.heic", f"photo {number}")
    put(tmp_path, f"{MONTH}/{NAME}-003.heic", "IMG_0182.HEIC")
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/{NAME}-003.heic")
    ]


def test_a_copy_past_a_gap_whose_edits_differ_moves_on(tmp_path: Path) -> None:
    """The copy under -002 has other edits beside it, so the photo takes the free -001."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "another photo")
    put(tmp_path, f"{MONTH}/{NAME}-002.heic", "IMG_0182.HEIC")
    put(tmp_path, f"{MONTH}/{NAME}-002.aae", "other edits")
    assert run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE")) == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_a_copy_that_the_run_itself_puts_past_a_gap_is_found(tmp_path: Path) -> None:
    """The first picture skips -001 for its edits, and the second one is a copy of it."""
    put(tmp_path, "others/pic-10x10.png", "another picture")
    put(tmp_path, "others/pic-10x10-001.aae", "other edits")
    actions = run(
        tmp_path,
        Media("pic-10x10.PNG", size="10x10"),
        Media("pic-10x10.AAE"),
        Media("pic.PNG", size="10x10"),
        kinds={"pic-10x10.PNG": Kind.OTHER, "pic.PNG": Kind.OTHER},
        content="one picture",
    )
    assert actions == [
        move("pic-10x10.PNG", "others/pic-10x10-002.png"),
        move("pic-10x10.AAE", "others/pic-10x10-002.aae"),
        Drop(PurePath("pic.PNG"), "a copy of others/pic-10x10-002.png"),
    ]


# Which of two copies stays


def test_two_copies_under_each_other_s_names_are_both_kept(tmp_path: Path) -> None:
    """Each looks like a copy of the other, so deleting one per the other would delete both."""
    actions = run(
        tmp_path,
        photo(f"{NAME}.heic", taken=datetime(2026, 12, 14)),
        photo("20261214_000000.heic"),
        layout=RENAME,
        content="one image",
    )
    assert not [action for action in actions if isinstance(action, Drop)]


@pytest.mark.parametrize("other", ["IMG_0182.HEIC", f"{NAME}-001.heic", "0001.heic"])
def test_of_two_copies_in_place_the_named_one_stays(tmp_path: Path, other: str) -> None:
    """Deleting the named one would leave a second run a rename to do."""
    actions = run(tmp_path, photo(f"{NAME}.heic"), photo(other), layout=RENAME, content="one image")
    assert actions == [Drop(PurePath(other), f"a copy of {NAME}.heic")]


def test_of_two_copies_that_both_move_the_named_one_goes_first(tmp_path: Path) -> None:
    """Its name says it was sorted before, and the other sorts before it by name alone."""
    actions = run(tmp_path, photo(f"{NAME}.heic"), photo("0001.heic"), content="one image")
    assert actions == [
        move(f"{NAME}.heic", f"2026/12/{NAME}.heic"),
        Drop(PurePath("0001.heic"), f"a copy of 2026/12/{NAME}.heic"),
    ]


def test_a_deleted_copy_frees_its_name(tmp_path: Path) -> None:
    """Its photo is dated for another name, so the photo dated for this one takes it."""
    put(tmp_path, "20261214_000000.heic", f"{NAME}.heic")
    actions = run(
        tmp_path,
        photo(f"{NAME}.heic", taken=datetime(2026, 12, 14)),
        photo("IMG_0002.heic"),
        layout=RENAME,
    )
    assert actions == [
        Drop(PurePath(f"{NAME}.heic"), "a copy of 20261214_000000.heic"),
        move("IMG_0002.heic", f"{NAME}.heic"),
    ]


def test_a_copy_under_a_later_number_waits_and_goes(tmp_path: Path) -> None:
    """The copy sorts first, waits for the file with the name, and is deleted as its copy."""
    actions = run(
        tmp_path,
        photo(f"{NAME}.heic", subsec="500"),
        photo(f"{NAME}-001.heic", subsec="100"),
        layout=RENAME,
        content="one image",
    )
    assert actions == [Drop(PurePath(f"{NAME}-001.heic"), f"a copy of {NAME}.heic")]


def test_a_low_resolution_copy_that_stays_with_its_clip_is_an_original(tmp_path: Path) -> None:
    """The clip cannot move, so it stays whole even when .LRF files go, and a stray copy goes."""
    actions = run(
        tmp_path,
        photo(f"{NAME}.mp4", make="DJI"),
        Media(f"{NAME}.lrf"),
        photo("DJI_0099.LRF"),
        Media("others"),
        layout=RENAME,
        kinds={f"{NAME}.mp4": Kind.OTHER, "DJI_0099.LRF": Kind.CAMERA, "others": Kind.OTHER},
        delete_lrf=True,
        content="the same",
    )
    assert actions == [
        Keep(PurePath("others"), "not moved, others is not a folder"),
        Keep(PurePath(f"{NAME}.mp4"), "not moved, others is not a folder"),
        Keep(PurePath(f"{NAME}.lrf"), f"stays with {NAME}.mp4"),
        Drop(PurePath("DJI_0099.LRF"), f"a copy of {NAME}.lrf"),
    ]


# Links and folders


def test_a_hard_link_at_the_target_makes_the_source_a_copy(tmp_path: Path) -> None:
    """The two names share one file, so the source goes and the date folder keeps the photo."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "IMG_0182.HEIC")
    (tmp_path / "IMG_0182.HEIC").hardlink_to(tmp_path / MONTH / f"{NAME}.heic")
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/{NAME}.heic")
    ]


@pytest.mark.parametrize("points_to", ["../../IMG_0182.HEIC", "gone.heic"])
def test_a_link_at_the_target_is_never_the_original(tmp_path: Path, points_to: str) -> None:
    """Deleting the source would break the link, so the source takes a copy number."""
    folder = tmp_path / MONTH
    folder.mkdir(parents=True)
    (folder / f"{NAME}.heic").symlink_to(points_to)
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}-001.heic")
    ]


def test_a_folder_at_the_target_is_never_the_original(tmp_path: Path) -> None:
    """A folder is not a copy of anything, so the photo takes a copy number."""
    (tmp_path / MONTH / f"{NAME}.heic").mkdir(parents=True)
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}-001.heic")
    ]
