"""Grouping each photo with the files that move with it."""

from datetime import datetime

import pytest
from helpers import index, photo, screenshot

from tidymedia.followers import group
from tidymedia.models import Follower, Group, Media


def test_a_live_photo_video_follows_its_still() -> None:
    """The two share a ContentIdentifier."""
    files = index(photo("IMG_0045.HEIC", content_id="A"), photo("IMG_0045.MOV", content_id="A"))
    assert group(files) == [Group("IMG_0045.HEIC", (Follower("IMG_0045.MOV", ""),))]


def test_a_video_with_another_content_id_stands_alone() -> None:
    """A video and a photo that only share a number after the counter wrapped are not a pair."""
    files = index(photo("IMG_0045.HEIC", content_id="A"), photo("IMG_0045.MOV", content_id="B"))
    assert group(files) == [Group("IMG_0045.HEIC"), Group("IMG_0045.MOV")]


def test_a_video_without_a_content_id_stands_alone() -> None:
    """Without the identifier there is nothing to pair by."""
    files = index(photo("IMG_0050.HEIC"), photo("IMG_0050.MOV"))
    assert group(files) == [Group("IMG_0050.HEIC"), Group("IMG_0050.MOV")]


def test_a_live_video_whose_still_is_gone_stands_alone() -> None:
    """The video still carries the identifier, but no still of its number is there."""
    files = index(photo("IMG_0045.MOV", content_id="A"))
    assert group(files) == [Group("IMG_0045.MOV")]


def test_an_edit_without_tags_or_a_photo_stands_alone() -> None:
    """With nothing to say its kind and no photo of its number, the edit is a photo of its own."""
    files = index(Media("IMG_E0045.HEIC"))
    assert group(files) == [Group("IMG_E0045.HEIC")]


def test_a_live_video_finds_its_still_among_two_of_its_number() -> None:
    """A .DNG sorts before the .HEIC, and the identifier still picks the right one."""
    files = index(
        photo("IMG_0020.DNG", content_id="A"),
        photo("IMG_0020.HEIC", content_id="B"),
        photo("IMG_0020.MOV", content_id="B"),
    )
    assert group(files) == [
        Group("IMG_0020.DNG"),
        Group("IMG_0020.HEIC", (Follower("IMG_0020.MOV", ""),)),
    ]


def test_an_edit_and_its_sidecars_follow_the_photo() -> None:
    """The edited photo, the edits and the camera's adjustments, each with its own tag."""
    files = index(
        photo("IMG_0182.HEIC"),
        photo("IMG_E0182.HEIC"),
        Media("IMG_0182.AAE"),
        Media("IMG_O0182.AAE"),
    )
    assert group(files) == [
        Group(
            "IMG_0182.HEIC",
            (
                Follower("IMG_0182.AAE", ""),
                Follower("IMG_E0182.HEIC", "_E"),
                Follower("IMG_O0182.AAE", "_O"),
            ),
        )
    ]


def test_renamed_followers_still_follow() -> None:
    """A second run finds the followers under the names the first run gave them."""
    files = index(
        photo("20261213_121249.heic"),
        photo("20261213_121249_E.heic"),
        Media("20261213_121249.aae"),
        Media("20261213_121249_O.aae"),
    )
    assert group(files) == [
        Group(
            "20261213_121249.heic",
            (
                Follower("20261213_121249.aae", ""),
                Follower("20261213_121249_E.heic", "_E"),
                Follower("20261213_121249_O.aae", "_O"),
            ),
        )
    ]


def test_lowercase_iphone_names_are_followers_too() -> None:
    """A file renamed to lowercase by hand keeps its tag, in capitals."""
    files = index(photo("img_0182.heic"), photo("img_e0182.heic"), Media("img_o0182.aae"))
    assert group(files) == [
        Group("img_0182.heic", (Follower("img_e0182.heic", "_E"), Follower("img_o0182.aae", "_O")))
    ]


def test_a_screenshot_edit_follows_the_screenshot_of_its_number() -> None:
    """A camera photo with the same number sorts first, and the edit and its .AAE pass it by."""
    files = index(
        photo("IMG_0001.HEIC"),
        screenshot("IMG_0001.PNG"),
        screenshot("IMG_E0001.JPG"),
        Media("IMG_0001.AAE"),
    )
    assert group(files) == [
        Group("IMG_0001.HEIC"),
        Group("IMG_0001.PNG", (Follower("IMG_0001.AAE", ""), Follower("IMG_E0001.JPG", "_E"))),
    ]


def test_an_edited_video_follows_the_video() -> None:
    """A video with no still of its number leads its own edits."""
    files = index(photo("IMG_0050.MOV"), photo("IMG_E0050.MOV"), Media("IMG_0050.AAE"))
    assert group(files) == [
        Group("IMG_0050.MOV", (Follower("IMG_0050.AAE", ""), Follower("IMG_E0050.MOV", "_E")))
    ]


def test_the_jpeg_of_a_raw_follows_it_with_everything_else() -> None:
    """The camera wrote both for one shot, and the rest of the shot finds the RAW through either."""
    files = index(
        photo("IMG_0020.DNG"),
        photo("IMG_0020.HEIC", content_id="A"),
        photo("IMG_0020.MOV", content_id="A"),
        photo("IMG_E0020.MOV"),
        Media("IMG_0020.AAE"),
    )
    assert group(files) == [
        Group(
            "IMG_0020.DNG",
            (
                Follower("IMG_0020.AAE", ""),
                Follower("IMG_0020.HEIC", ""),
                Follower("IMG_0020.MOV", ""),
                Follower("IMG_E0020.MOV", "_E"),
            ),
        )
    ]


@pytest.mark.parametrize(
    "other",
    [
        photo("IMG_0020.JPG", taken=datetime(2026, 12, 13, 12, 12, 50)),
        photo("IMG_0020.JPG", subsec="5"),
        photo("IMG_0020.JPG", make="Canon"),
        photo("IMG_0021.JPG"),
    ],
)
def test_a_photo_of_another_moment_or_camera_leaves_the_raw_alone(other: Media) -> None:
    """After the counter wraps, a RAW and a JPEG can share no more than their number."""
    assert group(index(photo("IMG_0020.CR3"), other)) == [Group("IMG_0020.CR3"), Group(other.name)]


def test_a_raw_and_a_jpeg_without_a_date_stand_alone() -> None:
    """Nothing but the number links them."""
    files = index(photo("IMG_0020.CR3", taken=None), photo("IMG_0020.JPG", taken=None))
    assert group(files) == [Group("IMG_0020.CR3"), Group("IMG_0020.JPG")]


@pytest.mark.parametrize("suffix", ["HEIC", "MOV"])
def test_an_edit_never_follows_a_photo_with_another_identifier(suffix: str) -> None:
    """Two shots share a number after the counter wraps, and the identifier tells them apart."""
    files = index(
        photo(f"IMG_0045.{suffix}", content_id="A"), photo(f"IMG_E0045.{suffix}", content_id="B")
    )
    assert group(files) == [Group(f"IMG_0045.{suffix}"), Group(f"IMG_E0045.{suffix}")]


@pytest.mark.parametrize("content_id", ["B", None])
def test_an_edited_live_video_leaves_the_video_of_another_shot_alone(
    content_id: str | None,
) -> None:
    """The still has its identifier, and the video of its number has another or none."""
    files = index(
        photo("IMG_0045.HEIC", content_id="A"),
        photo("IMG_0045.MOV", content_id=content_id),
        photo("IMG_E0045.MOV", content_id="A"),
    )
    assert group(files) == [
        Group("IMG_0045.HEIC", (Follower("IMG_E0045.MOV", "_E"),)),
        Group("IMG_0045.MOV"),
    ]


def test_edits_stand_alone_between_two_photos_that_say_nothing() -> None:
    """Two saved pictures share a number, and no tag says which one was edited."""
    files = index(Media("IMG_0001.JPG"), Media("IMG_0001.PNG"), Media("IMG_0001.AAE"))
    assert group(files) == [Group("IMG_0001.AAE"), Group("IMG_0001.JPG"), Group("IMG_0001.PNG")]


def test_edits_follow_a_live_photo_that_says_nothing() -> None:
    """The still and its video share a number too, but they are one photo."""
    files = index(
        Media("IMG_0001.HEIC", content_id="A"),
        Media("IMG_0001.MOV", content_id="A"),
        Media("IMG_0001.AAE"),
    )
    assert group(files) == [
        Group("IMG_0001.HEIC", (Follower("IMG_0001.AAE", ""), Follower("IMG_0001.MOV", "")))
    ]


@pytest.mark.parametrize("sidecar", ["DJI_0002.SRT", "DJI_0002.LRF", "DJI_0002.CPF"])
def test_clip_sidecars_follow_a_mov_too(sidecar: str) -> None:
    """Some cameras write their clips as .MOV, and an .MP4 of the name comes before one."""
    mov = photo("DJI_0002.MOV")
    assert group(index(mov, Media(sidecar))) == [Group(mov.name, (Follower(sidecar, ""),))]
    assert group(index(mov, photo("DJI_0002.MP4"), Media(sidecar))) == [
        Group(mov.name),
        Group("DJI_0002.MP4", (Follower(sidecar, ""),)),
    ]


def test_clip_sidecars_follow_the_mp4() -> None:
    """Canon writes a .CPF beside each clip, DJI a .SRT and a low-resolution .LRF."""
    files = index(
        photo("MVI_0001.MP4"),
        Media("MVI_0001.CPF"),
        photo("DJI_0002.MP4"),
        Media("DJI_0002.SRT"),
        Media("DJI_0002.LRF"),
    )
    assert group(files) == [
        Group("DJI_0002.MP4", (Follower("DJI_0002.LRF", ""), Follower("DJI_0002.SRT", ""))),
        Group("MVI_0001.MP4", (Follower("MVI_0001.CPF", ""),)),
    ]


def test_a_sidecar_without_its_photo_stands_alone() -> None:
    """Nothing is there to follow, so it is a group of its own and stays as it is."""
    files = index(Media("IMG_0300.AAE"), Media("DJI_0003.SRT"), photo("IMG_E0301.HEIC"))
    assert group(files) == [Group("DJI_0003.SRT"), Group("IMG_0300.AAE"), Group("IMG_E0301.HEIC")]


def test_a_screenshot_edit_never_follows_a_camera_photo() -> None:
    """Without its screenshot the edit leads its own group, and the .AAE goes with it."""
    files = index(photo("IMG_0001.HEIC"), screenshot("IMG_E0001.JPG"), Media("IMG_0001.AAE"))
    assert group(files) == [
        Group("IMG_0001.HEIC"),
        Group("IMG_E0001.JPG", (Follower("IMG_0001.AAE", ""),)),
    ]


def test_the_camera_adjustments_follow_the_camera_photo() -> None:
    """The screenshot of the same number was edited, but the camera wrote the adjustments."""
    files = index(
        photo("IMG_0001.HEIC"),
        Media("IMG_O0001.AAE"),
        screenshot("IMG_0001.PNG"),
        screenshot("IMG_E0001.JPG"),
        Media("IMG_0001.AAE"),
    )
    assert group(files) == [
        Group("IMG_0001.HEIC", (Follower("IMG_O0001.AAE", "_O"),)),
        Group("IMG_0001.PNG", (Follower("IMG_0001.AAE", ""), Follower("IMG_E0001.JPG", "_E"))),
    ]


def test_followers_of_a_live_video_join_its_still() -> None:
    """An edit and an .AAE that pick the video still end up in the group, beside the still."""
    files = index(
        Media("IMG_0045.HEIC", content_id="A"),
        photo("IMG_0045.MOV", content_id="A"),
        photo("IMG_E0045.MOV"),
        Media("IMG_0045.AAE"),
    )
    assert group(files) == [
        Group(
            "IMG_0045.HEIC",
            (
                Follower("IMG_0045.AAE", ""),
                Follower("IMG_0045.MOV", ""),
                Follower("IMG_E0045.MOV", "_E"),
            ),
        )
    ]


def test_an_edited_video_passes_a_still_of_its_number_by() -> None:
    """After the counter wraps, a still that is not the video's Live Photo leaves its edit be."""
    files = index(
        photo("IMG_0050.HEIC"),
        photo("IMG_0050.MOV"),
        photo("IMG_E0050.MOV"),
        Media("IMG_0050.AAE"),
    )
    assert group(files) == [
        Group("IMG_0050.HEIC"),
        Group("IMG_0050.MOV", (Follower("IMG_0050.AAE", ""), Follower("IMG_E0050.MOV", "_E"))),
    ]


@pytest.mark.parametrize(
    ("edit", "still", "video", "original"),
    [
        ("IMG_E0050.MP4", "IMG_0050.HEIC", "IMG_0050.MOV", "IMG_0050.MOV"),
        ("IMG_E0050.JPG", "IMG_0050.PNG", "IMG_0050.MOV", "IMG_0050.PNG"),
    ],
)
def test_an_edit_in_another_format_follows_a_file_of_its_own_sort(
    edit: str, still: str, video: str, original: str
) -> None:
    """A video is edited into a video, and a photo into a photo, whatever comes first by name."""
    groups = group(index(photo(still), photo(video), photo(edit)))
    assert Group(original, (Follower(edit, "_E"),)) in groups


@pytest.mark.parametrize(
    ("edit", "other"),
    [
        (photo("IMG_E0050.HEIC"), photo("IMG_0050.MOV")),
        (photo("IMG_E0050.MOV"), photo("IMG_0050.HEIC")),
        (photo("IMG_E0050.HEIC"), Media("IMG_0050.XMP")),
        (Media("IMG_E0050.XMP"), photo("IMG_0050.HEIC")),
    ],
)
def test_an_edit_never_follows_a_file_of_another_sort(edit: Media, other: Media) -> None:
    """A video, a photo and a text file can share a number, and none is an edit of another."""
    assert group(index(edit, other)) == [Group(other.name), Group(edit.name)]


def test_the_tags_of_a_photo_follow_it_and_leave_its_edits_be() -> None:
    """Lightroom writes an .XMP beside a photo, and it is no second photo to choose from."""
    files = index(photo("IMG_0001.HEIC"), Media("IMG_0001.AAE"), Media("IMG_0001.XMP"))
    assert group(files) == [
        Group("IMG_0001.HEIC", (Follower("IMG_0001.AAE", ""), Follower("IMG_0001.XMP", "")))
    ]


@pytest.mark.parametrize(
    ("name", "tag"), [("IMG_0001.xmp", ""), ("img_0001.xmp", ""), ("IMG_0001.CR3.xmp", ".cr3")]
)
def test_tags_follow_the_photo_in_their_name(name: str, tag: str) -> None:
    """Lightroom leaves the photo's extension out, and darktable keeps it."""
    files = index(photo("IMG_0001.CR3"), Media(name))
    assert group(files) == [Group("IMG_0001.CR3", (Follower(name, tag),))]


def test_the_tags_of_a_follower_go_with_its_group() -> None:
    """A JPEG and an edit each have tags, and both follow the RAW."""
    files = index(
        photo("IMG_0001.DNG"),
        photo("IMG_0001.JPG"),
        photo("IMG_E0001.JPG"),
        Media("IMG_0001.xmp"),
        Media("IMG_0001.JPG.xmp"),
        Media("IMG_E0001.xmp"),
        Media("IMG_E0001.JPG.xmp"),
    )
    assert group(files) == [
        Group(
            "IMG_0001.DNG",
            (
                Follower("IMG_0001.JPG", ""),
                Follower("IMG_0001.JPG.xmp", ".jpg"),
                Follower("IMG_0001.xmp", ""),
                Follower("IMG_E0001.JPG", "_E"),
                Follower("IMG_E0001.JPG.xmp", "_E.jpg"),
                Follower("IMG_E0001.xmp", "_E"),
            ),
        )
    ]


def test_tags_go_with_a_photo_before_a_video_of_its_name() -> None:
    """The programs that write tags for a video put its extension in the name."""
    files = index(
        photo("IMG_0050.HEIC"),
        photo("IMG_0050.MOV"),
        Media("IMG_0050.xmp"),
        Media("IMG_0050.MOV.xmp"),
    )
    assert group(files) == [
        Group("IMG_0050.HEIC", (Follower("IMG_0050.xmp", ""),)),
        Group("IMG_0050.MOV", (Follower("IMG_0050.MOV.xmp", ".mov"),)),
    ]


def test_tags_follow_a_video_that_has_the_name_alone() -> None:
    """No photo is there to mistake it for."""
    files = index(photo("DJI_0002.MP4"), Media("DJI_0002.xmp"))
    assert group(files) == [Group("DJI_0002.MP4", (Follower("DJI_0002.xmp", ""),))]


def test_tags_stand_alone_between_two_photos_of_their_name() -> None:
    """A screenshot has the number of a camera photo, and nothing says whose tags they are."""
    files = index(photo("IMG_0001.HEIC"), screenshot("IMG_0001.PNG"), Media("IMG_0001.xmp"))
    assert Group("IMG_0001.xmp") in group(files)


def test_the_tags_of_an_edit_that_stands_alone_stay_with_it() -> None:
    """
    Two edits want one name.

    The tags of the second never land beside the first.
    """
    files = index(
        photo("IMG_0182-4032x3024.HEIC"),
        photo("IMG_0182-4032x3024_E.HEIC"),
        photo("IMG_E0182-4032x3024.HEIC"),
        Media("IMG_E0182-4032x3024.xmp"),
    )
    assert group(files)[1] == Group(
        "IMG_E0182-4032x3024.HEIC", (Follower("IMG_E0182-4032x3024.xmp", ""),)
    )


def test_an_edited_live_video_follows_the_still_when_its_own_original_is_gone() -> None:
    """The ContentIdentifier links it to the still, as it links the video that is gone."""
    files = index(photo("IMG_0045.HEIC", content_id="A"), photo("IMG_E0045.MOV", content_id="A"))
    assert group(files) == [Group("IMG_0045.HEIC", (Follower("IMG_E0045.MOV", "_E"),))]


def test_an_edited_mp4_follows_the_mp4() -> None:
    """A screen recording is an .MP4, and the iPhone edits it like a video."""
    files = index(photo("IMG_0060.MP4"), photo("IMG_E0060.MP4"), Media("IMG_0060.AAE"))
    assert group(files) == [
        Group("IMG_0060.MP4", (Follower("IMG_0060.AAE", ""), Follower("IMG_E0060.MP4", "_E")))
    ]


def test_followers_match_their_photo_in_any_case() -> None:
    """A name typed by hand in lower case still finds its photo."""
    files = index(
        photo("IMG_0182.HEIC"), Media("img_0182.aae"), photo("MVI_0001.MP4"), Media("mvi_0001.cpf")
    )
    assert group(files) == [
        Group("IMG_0182.HEIC", (Follower("img_0182.aae", ""),)),
        Group("MVI_0001.MP4", (Follower("mvi_0001.cpf", ""),)),
    ]


def test_a_clip_sidecar_belongs_to_the_clip_of_its_whole_name() -> None:
    """``clip_E.SRT`` is not an edit, so it never follows ``clip.MP4``."""
    files = index(photo("clip.MP4"), Media("clip_E.SRT"))
    assert group(files) == [Group("clip.MP4"), Group("clip_E.SRT")]


def test_an_edit_without_tags_follows_the_first_photo_of_its_number() -> None:
    """Its kind is unknown, so any photo of its number will do."""
    files = index(photo("IMG_0001.HEIC"), screenshot("IMG_0001.PNG"), Media("IMG_E0001.JPG"))
    assert group(files) == [
        Group("IMG_0001.HEIC", (Follower("IMG_E0001.JPG", "_E"),)),
        Group("IMG_0001.PNG"),
    ]


@pytest.mark.parametrize("other", [screenshot("IMG_0001.PNG"), Media("IMG_0001.PNG")])
def test_the_camera_adjustments_follow_nothing_but_the_camera_photo(other: Media) -> None:
    """Without it they stand alone, beside a screenshot or a picture saved from another app."""
    files = index(other, Media("IMG_O0001.AAE"))
    assert group(files) == [Group("IMG_0001.PNG"), Group("IMG_O0001.AAE")]


def test_an_edited_mp4_follows_the_mp4_before_a_mov_of_its_number() -> None:
    """The .MOV is another video that only shares the number."""
    files = index(photo("IMG_0060.MOV"), photo("IMG_0060.MP4"), photo("IMG_E0060.MP4"))
    assert group(files) == [
        Group("IMG_0060.MOV"),
        Group("IMG_0060.MP4", (Follower("IMG_E0060.MP4", "_E"),)),
    ]


def test_an_edit_without_tags_prefers_a_photo_without_tags() -> None:
    """A picture saved from another app and its edit carry no make, the camera's photo does."""
    files = index(photo("IMG_0001.HEIC"), Media("IMG_0001.PNG"), Media("IMG_E0001.JPG"))
    assert group(files) == [
        Group("IMG_0001.HEIC"),
        Group("IMG_0001.PNG", (Follower("IMG_E0001.JPG", "_E"),)),
    ]


@pytest.mark.parametrize("other", [screenshot("IMG_0001.PNG"), Media("IMG_0001.PNG")])
def test_edits_without_an_edit_stand_alone_between_two_kinds(other: Media) -> None:
    """Another picture has the number of a camera photo, and nothing says which one was edited."""
    files = index(photo("IMG_0001.HEIC"), other, Media("IMG_0001.AAE"))
    assert group(files) == [Group("IMG_0001.AAE"), Group("IMG_0001.HEIC"), Group("IMG_0001.PNG")]


def test_edits_stand_alone_when_photos_of_two_kinds_were_edited() -> None:
    """One .AAE is there for a camera photo and a screenshot that each have an edit."""
    files = index(
        photo("IMG_0001.HEIC"),
        photo("IMG_E0001.HEIC"),
        screenshot("IMG_0001.PNG"),
        screenshot("IMG_E0001.PNG"),
        Media("IMG_0001.AAE"),
    )
    assert group(files) == [
        Group("IMG_0001.AAE"),
        Group("IMG_0001.HEIC", (Follower("IMG_E0001.HEIC", "_E"),)),
        Group("IMG_0001.PNG", (Follower("IMG_E0001.PNG", "_E"),)),
    ]


def test_edits_without_an_edit_follow_a_live_photo() -> None:
    """The still and its video are both the camera's, so the edits go with the still."""
    files = index(
        photo("IMG_0045.HEIC", content_id="A"),
        photo("IMG_0045.MOV", content_id="A"),
        Media("IMG_0045.AAE"),
    )
    assert group(files) == [
        Group("IMG_0045.HEIC", (Follower("IMG_0045.AAE", ""), Follower("IMG_0045.MOV", "")))
    ]


@pytest.mark.parametrize(
    ("still", "name"),
    [
        ("beach.JPG", "beach_O.JPG"),
        ("IMG_0001.JPG", "IMG_O0001.JPG"),
        ("20261213_121249.jpg", "20261213_121249_O.jpg"),
    ],
)
def test_a_photo_named_like_the_adjustments_is_a_photo(still: str, name: str) -> None:
    """The camera's adjustments are only ever an .AAE, so ``_O`` on a photo says nothing."""
    assert group(index(photo(still), photo(name))) == [Group(still), Group(name)]


@pytest.mark.parametrize("name", ["trip_E.JPG", "trip-north_E.JPG"])
def test_a_name_ending_in_e_that_no_run_gave_is_a_photo(name: str) -> None:
    """Only a date or a name with its size added carries a tag at its end."""
    files = index(photo("trip.JPG"), photo("trip-north.JPG"), photo(name))
    assert all(not each.followers for each in group(files))


@pytest.mark.parametrize(
    ("master", "edit"),
    [
        ("20261213_121249-001.heic", "20261213_121249-001_E.heic"),
        ("saved-10x10.png", "saved-10x10_E.png"),
        ("saved-10x10-002.png", "saved-10x10-002_E.png"),
    ],
)
def test_an_edit_under_a_name_a_run_gave_follows_its_photo(master: str, edit: str) -> None:
    """A copy number or an image size in front of the tag still leaves the photo's name."""
    files = index(photo(master), photo(edit))
    assert group(files) == [Group(master, (Follower(edit, "_E"),))]


def test_of_two_edits_that_want_one_name_the_second_stands_alone() -> None:
    """Both would be ``X_E.heic`` beside the photo, and nothing says which one belongs there."""
    files = index(
        photo("IMG_0182-4032x3024.HEIC"),
        photo("IMG_0182-4032x3024_E.HEIC"),
        photo("IMG_E0182-4032x3024.HEIC"),
    )
    assert group(files) == [
        Group("IMG_0182-4032x3024.HEIC", (Follower("IMG_0182-4032x3024_E.HEIC", "_E"),)),
        Group("IMG_E0182-4032x3024.HEIC"),
    ]


def test_a_renamed_edit_follows_the_still_of_its_own_extension() -> None:
    """
    A RAW photo from the same second shares the stem, and sorts first by name.

    The edit and its .AAE still go with the photo that was edited, so a second run changes nothing.
    """
    files = index(
        photo("20261213_121249.dng", subsec="1"),
        photo("20261213_121249.heic"),
        photo("20261213_121249_E.heic"),
        Media("20261213_121249.aae"),
    )
    assert group(files) == [
        Group("20261213_121249.dng"),
        Group(
            "20261213_121249.heic",
            (Follower("20261213_121249.aae", ""), Follower("20261213_121249_E.heic", "_E")),
        ),
    ]


def test_an_aae_named_like_an_edit_is_no_adjustments() -> None:
    """``IMG_E0001.AAE`` is no file the camera writes, so it goes with no camera photo."""
    files = index(
        photo("IMG_0001.HEIC"),
        screenshot("IMG_0001.PNG"),
        screenshot("IMG_E0001.PNG"),
        Media("IMG_E0001.AAE"),
    )
    assert group(files) == [
        Group("IMG_0001.HEIC"),
        Group("IMG_0001.PNG", (Follower("IMG_E0001.PNG", "_E"),)),
        Group("IMG_E0001.AAE"),
    ]


def test_the_camera_s_adjustments_follow_the_edited_photo() -> None:
    """A RAW photo from the same second sorts first, but the edits are to the HEIC."""
    files = index(
        photo("20261213_121249.dng", subsec="1"),
        photo("20261213_121249.heic"),
        photo("20261213_121249_E.heic"),
        Media("20261213_121249_O.aae"),
    )
    assert group(files) == [
        Group("20261213_121249.dng"),
        Group(
            "20261213_121249.heic",
            (Follower("20261213_121249_E.heic", "_E"), Follower("20261213_121249_O.aae", "_O")),
        ),
    ]


@pytest.mark.parametrize("still", ["IMG_E0045.HEIC", "img_e0045.heic"])
def test_an_edited_live_photo_stays_together_without_the_original(still: str) -> None:
    """The edited still leads as a photo, so its video takes its name without a tag."""
    files = index(
        photo(still, content_id="A"),
        photo("IMG_E0045.MOV", content_id="A"),
        Media("IMG_0045.AAE"),
    )
    assert group(files) == [
        Group(still, (Follower("IMG_0045.AAE", ""), Follower("IMG_E0045.MOV", "")))
    ]


def test_an_edited_video_of_another_photo_stands_alone() -> None:
    """Without the original, only the ContentIdentifier links the two edits of one number."""
    files = index(photo("IMG_E0045.HEIC", content_id="A"), photo("IMG_E0045.MOV", content_id="B"))
    assert group(files) == [Group("IMG_E0045.HEIC"), Group("IMG_E0045.MOV")]


def test_an_edit_alone_keeps_its_aae_once_renamed() -> None:
    """The edit took a size in its name, and its .AAE took the edit's name."""
    first = index(photo("IMG_E0182.HEIC", taken=None), Media("IMG_0182.AAE"))
    assert group(first) == [Group("IMG_E0182.HEIC", (Follower("IMG_0182.AAE", ""),))]
    second = index(photo("IMG_E0182-4032x3024.heic", taken=None), Media("IMG_E0182-4032x3024.aae"))
    assert group(second) == [
        Group("IMG_E0182-4032x3024.heic", (Follower("IMG_E0182-4032x3024.aae", ""),))
    ]
