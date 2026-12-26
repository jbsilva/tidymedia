"""
Where each file goes, and in what order.

What counts as a copy is in test_copies.py.
"""

from datetime import datetime
lazy from pathlib import Path, PurePath

import pytest
from helpers import MOVE, NAME, RENAME, TAKEN, move, photo, put, run, screenshot

from tidymedia.models import Drop, Keep, Kind, Media, Move


MONTH = "2026/12"


def test_a_photo_goes_to_its_date_folder_under_its_date(tmp_path: Path) -> None:
    """The extension goes to lower case with the new name."""
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic")]


def test_without_renaming_a_file_keeps_its_name(tmp_path: Path) -> None:
    """Only the folder changes, for the photo and for each follower."""
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_O0182.AAE"), layout=MOVE)
    assert actions == [
        move("IMG_0182.HEIC", f"{MONTH}/IMG_0182.HEIC"),
        move("IMG_O0182.AAE", f"{MONTH}/IMG_O0182.AAE"),
    ]


def test_without_date_folders_a_file_is_renamed_where_it_is(tmp_path: Path) -> None:
    """Only the name changes."""
    assert run(tmp_path, photo("IMG_0182.HEIC"), layout=RENAME) == [
        move("IMG_0182.HEIC", f"{NAME}.heic")
    ]


def test_a_file_with_nothing_to_go_by_stays(tmp_path: Path) -> None:
    """On a camera card a text file has no date and no size."""
    assert run(tmp_path, Media("notes.txt")) == []


def test_a_file_already_in_place_is_left_alone(tmp_path: Path) -> None:
    """A second run plans nothing, and the followers stay with the photo."""
    actions = run(tmp_path, photo(f"{NAME}.heic"), Media(f"{NAME}_O.aae"), layout=RENAME)
    assert actions == []


def test_an_extension_in_upper_case_goes_to_lower_case(tmp_path: Path) -> None:
    """On a disk that ignores case the new name looks taken, by the file itself."""
    actions = run(tmp_path, photo(f"{NAME}.HEIC"), Media(f"{NAME}.AAE"), layout=RENAME)
    assert actions == [
        move(f"{NAME}.HEIC", f"{NAME}.heic"),
        move(f"{NAME}.AAE", f"{NAME}.aae"),
    ]


# Followers


def test_tags_never_land_beside_another_photo(tmp_path: Path) -> None:
    """The first photo has no .XMP, so its name is free, but the tags are the second photo's."""
    files = [photo("IMG_0001.JPG"), photo("IMG_0002.JPG"), Media("IMG_0002.xmp")]
    assert run(tmp_path, *files) == [
        move("IMG_0001.JPG", f"{MONTH}/{NAME}.jpg"),
        move("IMG_0002.JPG", f"{MONTH}/{NAME}-001.jpg"),
        move("IMG_0002.xmp", f"{MONTH}/{NAME}-001.xmp"),
    ]


def test_tags_named_for_the_whole_file_keep_its_extension(tmp_path: Path) -> None:
    """``X.cr3.xmp`` is where darktable looks for the tags of ``X.cr3``."""
    assert run(tmp_path, photo("IMG_0002.CR3"), Media("IMG_0002.CR3.xmp")) == [
        move("IMG_0002.CR3", f"{MONTH}/{NAME}.cr3"),
        move("IMG_0002.CR3.xmp", f"{MONTH}/{NAME}.cr3.xmp"),
    ]


@pytest.mark.parametrize("attached", ["IMG_0002.xmp", "IMG_0002.AAE", "IMG_E0002.HEIC"])
@pytest.mark.parametrize(("raw", "heic"), [("1", "2"), ("2", "1")])
def test_an_edit_or_a_sidecar_never_stands_beside_two_photos(
    tmp_path: Path, raw: str, heic: str, attached: str
) -> None:
    """``X.xmp`` beside ``X.heic`` and another photo's ``X.dng`` could belong to either."""
    files = [
        photo("IMG_0001.DNG", subsec=raw),
        photo("IMG_0002.HEIC", subsec=heic),
        photo(attached) if attached.endswith("HEIC") else Media(attached),
    ]
    actions = run(tmp_path, *files)
    stems = {each.source.name: each.target.stem for each in actions if isinstance(each, Move)}
    first, later = sorted([(raw, "IMG_0001.DNG"), (heic, "IMG_0002.HEIC")])
    assert (stems[first[1]], stems[later[1]]) == (NAME, f"{NAME}-001")
    assert stems[attached].removesuffix("_E") == stems["IMG_0002.HEIC"]


def test_tags_on_disk_keep_another_photo_from_their_name(tmp_path: Path) -> None:
    """The photo of an earlier run has its tags beside it, and a new one leaves them to it."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "old")
    put(tmp_path, f"{MONTH}/{NAME}.xmp", "tags of old")
    assert run(tmp_path, photo("IMG_0001.DNG")) == [
        move("IMG_0001.DNG", f"{MONTH}/{NAME}-001.dng"),
    ]


@pytest.mark.parametrize("beside", [f"{NAME}_O.aae", f"{NAME}.xmp", f"{NAME}_E.heic"])
def test_new_edits_join_a_copy_that_has_a_sidecar(tmp_path: Path, beside: str) -> None:
    """What is beside the copy belongs to it, as no other photo has its name."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "same")
    put(tmp_path, f"{MONTH}/{beside}", "from an earlier import")
    assert run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), content="same") == [
        Drop(PurePath("IMG_0182.HEIC"), f"a copy of {MONTH}/{NAME}.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}.aae"),
    ]


@pytest.mark.parametrize("extensions", ["dng.xmp", "DNG.xmp", "dng.XMP"])
def test_tags_named_for_a_whole_file_keep_another_photo_from_its_name(
    tmp_path: Path, extensions: str
) -> None:
    """
    ``X.dng.xmp`` lost its photo, and a new ``X.dng`` would take it.

    ``X.heic`` would not.
    """
    put(tmp_path, f"{MONTH}/{NAME}.{extensions}", "tags of a photo that is gone")
    assert run(tmp_path, photo("IMG_0001.HEIC"), photo("IMG_0002.DNG")) == [
        move("IMG_0001.HEIC", f"{MONTH}/{NAME}.heic"),
        move("IMG_0002.DNG", f"{MONTH}/{NAME}-001.dng"),
    ]


def test_other_edits_in_upper_case_keep_a_photo_from_joining_its_copy(tmp_path: Path) -> None:
    """A disk that minds case can hold ``X.AAE`` and ``X.aae``, but a photo has one set of edits."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "photo")
    put(tmp_path, f"{MONTH}/{NAME}.AAE", "other edits")
    assert run(tmp_path, photo("IMG_0001.HEIC"), Media("IMG_0001.AAE"), content="photo") == [
        move("IMG_0001.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0001.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_edits_never_stand_beside_a_photo_in_upper_case(tmp_path: Path) -> None:
    """On a disk that minds case, ``X.HEIC`` leaves ``X.heic`` free and is still another photo."""
    put(tmp_path, f"{MONTH}/{NAME}.HEIC", "another photo")
    assert run(tmp_path, photo("IMG_0002.HEIC"), Media("IMG_0002.AAE")) == [
        move("IMG_0002.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0002.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_new_tags_never_join_a_copy_that_shares_its_name(tmp_path: Path) -> None:
    """The photo is there already, but so is another of its name, so the tags bring their own."""
    put(tmp_path, f"{MONTH}/{NAME}.heic", "same")
    put(tmp_path, f"{MONTH}/{NAME}.dng", "another")
    assert run(tmp_path, photo("IMG_0002.HEIC"), Media("IMG_0002.xmp"), content="same") == [
        move("IMG_0002.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0002.xmp", f"{MONTH}/{NAME}-001.xmp"),
    ]


def test_tags_join_a_copy_whose_name_changes_only_in_case(tmp_path: Path) -> None:
    """The copy leaves ``X.HEIC`` for ``X.heic``, and its old name is no other photo."""
    files = [photo(f"{NAME}.HEIC"), photo(f"{NAME}-001.HEIC"), Media(f"{NAME}-001.xmp")]
    assert run(tmp_path, *files, layout=RENAME, content="same") == [
        move(f"{NAME}.HEIC", f"{NAME}.heic"),
        Drop(PurePath(f"{NAME}-001.HEIC"), f"a copy of {NAME}.heic"),
        move(f"{NAME}-001.xmp", f"{NAME}.xmp"),
    ]


def test_tags_join_a_copy_beside_the_other_files_of_its_shot(tmp_path: Path) -> None:
    """The HEIC goes with the RAW that is the copy, so it is no other photo."""
    files = [
        photo(f"{NAME}.dng"),
        photo(f"{NAME}.HEIC"),
        photo(f"{NAME}-001.dng"),
        photo(f"{NAME}-001.jpg"),
        Media(f"{NAME}-001.xmp"),
    ]
    assert run(tmp_path, *files, layout=RENAME, content="same") == [
        move(f"{NAME}.HEIC", f"{NAME}.heic"),
        Drop(PurePath(f"{NAME}-001.dng"), f"a copy of {NAME}.dng"),
        move(f"{NAME}-001.jpg", f"{NAME}.jpg"),
        move(f"{NAME}-001.xmp", f"{NAME}.xmp"),
    ]


def test_photos_that_share_a_name_with_tags_keep_it(tmp_path: Path) -> None:
    """Nothing says whose tags they are, and a sorted folder stays as it is."""
    files = [photo(f"{NAME}.dng"), photo(f"{NAME}.heic"), Media(f"{NAME}.xmp")]
    assert run(tmp_path, *files, layout=RENAME) == []


def test_a_raw_and_its_jpeg_take_one_copy_number(tmp_path: Path) -> None:
    """The plain name is free for the RAW, but the JPEG there shows another photo."""
    files = [photo("IMG_0001.JPG"), photo("IMG_0002.DNG"), photo("IMG_0002.JPG")]
    assert run(tmp_path, *files) == [
        move("IMG_0001.JPG", f"{MONTH}/{NAME}.jpg"),
        move("IMG_0002.DNG", f"{MONTH}/{NAME}-001.dng"),
        move("IMG_0002.JPG", f"{MONTH}/{NAME}-001.jpg"),
    ]


def test_followers_take_the_photo_name_with_their_tag(tmp_path: Path) -> None:
    """The edit, the edits and the adjustments sit beside the photo under its new name."""
    actions = run(
        tmp_path,
        photo("IMG_0182.HEIC"),
        photo("IMG_E0182.HEIC", taken=datetime(2026, 12, 13, 12, 20)),
        Media("IMG_0182.AAE"),
        Media("IMG_O0182.AAE"),
    )
    assert actions == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}.aae"),
        move("IMG_E0182.HEIC", f"{MONTH}/{NAME}_E.heic"),
        move("IMG_O0182.AAE", f"{MONTH}/{NAME}_O.aae"),
    ]


def test_a_live_photo_video_takes_its_still_name(tmp_path: Path) -> None:
    """The video is dated three seconds later and still lands beside the still."""
    actions = run(
        tmp_path,
        photo("IMG_0045.HEIC", content_id="A"),
        photo("IMG_0045.MOV", content_id="A", taken=datetime(2026, 12, 13, 12, 12, 52)),
    )
    assert actions == [
        move("IMG_0045.HEIC", f"{MONTH}/{NAME}.heic"),
        move("IMG_0045.MOV", f"{MONTH}/{NAME}.mov"),
    ]


def test_a_live_photo_stays_together_beside_a_video_of_its_second(tmp_path: Path) -> None:
    """The video took the plain .mov name, so the whole Live Photo moves on to -001."""
    actions = run(
        tmp_path,
        photo("IMG_0001.MOV"),
        photo("IMG_0002.HEIC", content_id="A", subsec="200"),
        photo("IMG_0002.MOV", content_id="A", taken=datetime(2026, 12, 13, 12, 12, 52)),
    )
    assert actions == [
        move("IMG_0001.MOV", f"{MONTH}/{NAME}.mov"),
        move("IMG_0002.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0002.MOV", f"{MONTH}/{NAME}-001.mov"),
    ]


def test_a_group_takes_a_copy_number_free_for_every_follower(tmp_path: Path) -> None:
    """The photo's name is free, but the name its edits would take is not, so both move on."""
    put(tmp_path, f"{MONTH}/{NAME}.aae", "other edits")
    assert run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE")) == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0182.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_without_renaming_a_follower_s_taken_name_keeps_the_group(tmp_path: Path) -> None:
    """The photo's name is free, but its edits would land on other edits, so both stay."""
    put(tmp_path, f"{MONTH}/IMG_0182.AAE", "other edits")
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), layout=MOVE)
    assert actions == [
        Keep(PurePath("IMG_0182.HEIC"), "not moved, 2026/12/IMG_0182.AAE exists"),
        Keep(PurePath("IMG_0182.AAE"), "stays with IMG_0182.HEIC"),
    ]


def test_of_two_followers_that_want_one_name_the_second_stands_alone(tmp_path: Path) -> None:
    """
    An undated photo has an edit under its iPhone name and one under the renamed form.

    The second edit is named on its own, so a second run finds every file where it put it.
    """
    actions = run(
        tmp_path,
        photo("IMG_0182-4032x3024.HEIC", taken=None),
        photo("IMG_0182-4032x3024_E.HEIC", taken=None),
        photo("IMG_E0182-4032x3024.HEIC", taken=None),
    )
    assert actions == [
        move("IMG_0182-4032x3024.HEIC", "IMG_0182-4032x3024.heic"),
        move("IMG_0182-4032x3024_E.HEIC", "IMG_0182-4032x3024_E.heic"),
        move("IMG_E0182-4032x3024.HEIC", "IMG_E0182-4032x3024.heic"),
    ]


# The kinds of an iPhone import


def test_an_iphone_import_sends_each_kind_to_its_folder(tmp_path: Path) -> None:
    """
    App copies keep their names.

    A file with no date goes to the folder of its kind with its size added.
    """
    actions = run(
        tmp_path,
        photo("IMG_0182.HEIC"),
        screenshot("IMG_0001.PNG"),
        Media("EBLB8799.JPG", make="Arashi Vision", taken=TAKEN),
        Media("BXRA6229.PNG", size="1500x1500"),
        kinds={
            "IMG_0182.HEIC": Kind.CAMERA,
            "IMG_0001.PNG": Kind.SCREENSHOT,
            "EBLB8799.JPG": Kind.APP_COPY,
            "BXRA6229.PNG": Kind.OTHER,
        },
    )
    assert sorted(actions, key=str) == sorted(
        [
            move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic"),
            move("IMG_0001.PNG", f"screenshots/{MONTH}/{NAME}.png"),
            move("EBLB8799.JPG", "camera-copies/EBLB8799.JPG"),
            move("BXRA6229.PNG", "others/BXRA6229-1500x1500.png"),
        ],
        key=str,
    )


def test_an_app_copy_whose_name_is_taken_stays(tmp_path: Path) -> None:
    """A copy the camera's app made keeps its name, so it gets no copy number."""
    put(tmp_path, "camera-copies/EBLB8799.JPG", "another photo")
    actions = run(
        tmp_path,
        Media("EBLB8799.JPG", make="Arashi Vision", taken=TAKEN),
        kinds={"EBLB8799.JPG": Kind.APP_COPY},
    )
    assert actions == [
        Keep(PurePath("EBLB8799.JPG"), "not moved, camera-copies/EBLB8799.JPG exists")
    ]


# The order


def test_two_photos_in_one_second_get_copy_numbers_in_order(tmp_path: Path) -> None:
    """The earlier one by subsecond keeps the plain name, and its followers keep its number."""
    actions = run(
        tmp_path,
        photo("IMG_0002.HEIC", subsec="900"),
        Media("IMG_0002.AAE"),
        photo("IMG_0001.HEIC", subsec="100"),
    )
    assert actions == [
        move("IMG_0001.HEIC", f"{MONTH}/{NAME}.heic"),
        move("IMG_0002.HEIC", f"{MONTH}/{NAME}-001.heic"),
        move("IMG_0002.AAE", f"{MONTH}/{NAME}-001.aae"),
    ]


def test_a_file_with_a_date_is_planned_before_one_without(tmp_path: Path) -> None:
    """The plan runs in date order, and a file with no date comes last whatever its name."""
    actions = run(tmp_path, photo("b.jpg"), Media("a.png", size="10x10"), layout=RENAME)
    assert actions == [move("b.jpg", f"{NAME}.jpg"), move("a.png", "a-10x10.png")]


def test_a_photo_waits_for_a_file_to_leave_its_name(tmp_path: Path) -> None:
    """The file under this second's name was taken a second later, so it moves on first."""
    actions = run(
        tmp_path,
        photo("IMG_0182.HEIC"),
        photo(f"{NAME}.heic", taken=datetime(2026, 12, 13, 12, 12, 50)),
        layout=RENAME,
    )
    assert actions == [
        move(f"{NAME}.heic", "20261213_121250.heic"),
        move("IMG_0182.HEIC", f"{NAME}.heic"),
    ]


def test_two_files_that_hold_each_other_s_names_go_in_date_order(tmp_path: Path) -> None:
    """Neither can wait for the other, so the earlier photo goes first and takes a copy number."""
    actions = run(
        tmp_path,
        photo("20261213_121250.jpg"),
        photo(f"{NAME}.jpg", taken=datetime(2026, 12, 13, 12, 12, 50)),
        layout=RENAME,
    )
    assert actions == [
        move("20261213_121250.jpg", f"{NAME}-001.jpg"),
        move(f"{NAME}.jpg", "20261213_121250.jpg"),
    ]


def test_a_photo_waiting_for_one_of_two_that_hold_each_other_s_names_gets_its_own(
    tmp_path: Path,
) -> None:
    """Once the first of the two is placed the others wait again, so only one takes a number."""
    actions = run(
        tmp_path,
        photo("20261213_121250.jpg"),
        photo(f"{NAME}.jpg", taken=datetime(2026, 12, 13, 12, 12, 51)),
        photo("20261213_121251.jpg", taken=datetime(2026, 12, 13, 12, 12, 50)),
        layout=RENAME,
    )
    assert actions == [
        move("20261213_121250.jpg", f"{NAME}-001.jpg"),
        move("20261213_121251.jpg", "20261213_121250.jpg"),
        move(f"{NAME}.jpg", "20261213_121251.jpg"),
    ]


# A file where a folder goes


def test_a_file_where_the_date_folder_goes_keeps_the_group_in_place(tmp_path: Path) -> None:
    """No folder 2026 can be made beside a file of that name, so the photo and its edits stay."""
    actions = run(tmp_path, photo("IMG_0182.HEIC"), Media("IMG_0182.AAE"), Media("2026"))
    assert actions == [
        Keep(PurePath("IMG_0182.HEIC"), "not moved, 2026 is not a folder"),
        Keep(PurePath("IMG_0182.AAE"), "stays with IMG_0182.HEIC"),
    ]


def test_a_file_where_the_date_folder_goes_moves_away_first(tmp_path: Path) -> None:
    """The file named 2026 is of a later year, so it leaves and the folder 2026 can be made."""
    actions = run(tmp_path, photo("IMG_0182.HEIC"), photo("2026", taken=datetime(2027, 1, 2)))
    assert actions == [
        move("2026", "2027/01/20270102_000000"),
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic"),
    ]


def test_a_file_where_a_kind_s_folder_goes_keeps_that_kind_in_place(tmp_path: Path) -> None:
    """A file named others stays, and so does every other picture, while the camera's go on."""
    actions = run(
        tmp_path,
        photo("IMG_0182.HEIC"),
        Media("BXRA6229.PNG", size="1500x1500"),
        Media("others"),
        kinds={"IMG_0182.HEIC": Kind.CAMERA, "BXRA6229.PNG": Kind.OTHER, "others": Kind.OTHER},
    )
    assert actions == [
        move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic"),
        Keep(PurePath("others"), "not moved, others is not a folder"),
        Keep(PurePath("BXRA6229.PNG"), "not moved, others is not a folder"),
    ]


def test_a_link_to_a_folder_where_a_folder_goes_is_used(tmp_path: Path) -> None:
    """The date folder can sit on another disk, behind a link."""
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "2026").symlink_to("elsewhere")
    assert run(tmp_path, photo("IMG_0182.HEIC")) == [move("IMG_0182.HEIC", f"{MONTH}/{NAME}.heic")]


# A clip's low-resolution copy


def test_a_low_resolution_copy_follows_its_clip(tmp_path: Path) -> None:
    """It is deleted only on demand."""
    actions = run(tmp_path, photo("DJI_0002.MP4", make="DJI"), Media("DJI_0002.LRF"))
    assert actions == [
        move("DJI_0002.MP4", f"{MONTH}/{NAME}.mp4"),
        move("DJI_0002.LRF", f"{MONTH}/{NAME}.lrf"),
    ]


def test_delete_lrf_drops_the_low_resolution_copy(tmp_path: Path) -> None:
    """The .SRT still follows the clip."""
    actions = run(
        tmp_path,
        photo("DJI_0002.MP4", make="DJI"),
        Media("DJI_0002.LRF"),
        Media("DJI_0002.SRT"),
        delete_lrf=True,
    )
    assert actions == [
        move("DJI_0002.MP4", f"{MONTH}/{NAME}.mp4"),
        move("DJI_0002.SRT", f"{MONTH}/{NAME}.srt"),
        Drop(PurePath("DJI_0002.LRF"), "a low-resolution copy of DJI_0002.MP4"),
    ]


def test_delete_lrf_keeps_the_low_resolution_copy_of_a_clip_that_stays(tmp_path: Path) -> None:
    """The clip's name is taken in the date folder, so the clip, its .SRT and its .LRF all stay."""
    put(tmp_path, f"{MONTH}/DJI_0002.MP4", "another clip")
    actions = run(
        tmp_path,
        photo("DJI_0002.MP4", make="DJI"),
        Media("DJI_0002.LRF"),
        Media("DJI_0002.SRT"),
        layout=MOVE,
        delete_lrf=True,
    )
    assert actions == [
        Keep(PurePath("DJI_0002.MP4"), "not moved, 2026/12/DJI_0002.MP4 exists"),
        Keep(PurePath("DJI_0002.LRF"), "stays with DJI_0002.MP4"),
        Keep(PurePath("DJI_0002.SRT"), "stays with DJI_0002.MP4"),
    ]
