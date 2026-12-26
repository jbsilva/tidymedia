"""
Properties that hold for any folder, checked on folders Hypothesis makes up.

Each file holds its image and its tags as its content. Two files are copies when their images are
equal, as the image data hash decides, so a copy can carry other tags. A later run reads the tags
back from the file.

A photo can be the camera's, a screenshot or a picture with no tags, so most folders are iPhone
imports. It can bring its RAW file, the video of its Live Photo, which carries the photo's
ContentIdentifier, an edited copy, an .AAE and .XMP files, which hold no image. It is a HEIC or a
JPEG, so two photos from one second can share a name. Its extension can be in either case, so on a
disk that minds case two files can differ only there. Run the suite with ``--basetemp`` on such a
disk to check it.
"""

import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePath
lazy from collections.abc import Generator

from hypothesis import (
    given,
    strategies as st,
)
lazy import pytest

from tidymedia.apply import carry_out
from tidymedia.followers import group
from tidymedia.models import Drop, Keep, Layout, Media, Move
from tidymedia.naming import new_stem, numbered
from tidymedia.plan import plan
from tidymedia.triage import kinds
lazy from tidymedia.models import Action, Group


START = datetime(2026, 12, 13, 12, 0)
SIZE = "4032x3024"

stems = st.from_regex(r"[A-Za-z][A-Za-z0-9_]{0,11}", fullmatch=True)
sizes = st.from_regex(r"[1-9][0-9]{0,3}x[1-9][0-9]{0,3}", fullmatch=True)
pictures = st.sampled_from("ABC")
seconds = st.integers(0, 2)
fractions = st.sampled_from(["", "1", "5"])
# The fraction of a second of each picture's RAW. Every copy of a RAW has the same one.
RAW_FRACTIONS = {"A": "", "B": "1", "C": "5"}
suffixes = st.sampled_from([".HEIC", ".heic", ".JPG", ".jpg"])
# What the tags say of a photo's origin: the camera, a screenshot, or nothing.
origins = st.sampled_from(["Apple", "Apple", "Screenshot", ""])
# Few edits, so two photos often carry the same .AAE, as copies of one photo do.
edits = st.none() | st.sampled_from(["edits X", "edits Y"])
# The .XMP files a photo has: for its name, for its whole file name, and for its edited copy.
sidecars = st.sets(st.sampled_from(["name", "file", "edit"]))


@dataclass(frozen=True, slots=True)
class Shot:
    """A photo as the camera took it, with the files that belong to it."""

    name: str
    origin: str
    image: str
    second: int | None
    """The date, in seconds after START, or ``None`` for a photo without one."""

    subsec: str
    live: bool
    raw: bool
    edited: bool
    edits: str | None
    tags: frozenset[str]

    def files(self) -> dict[str, str]:
        """Give the name and the content of the photo and of each file that belongs to it."""
        path = PurePath(self.name)
        upper = path.suffix.isupper()
        # The camera writes the identifier into the still, so every copy of the image carries it.
        content_id = self.image
        second = "" if self.second is None else self.second
        files = {self.name: f"{self.image}|{self.origin}|{second}|{self.subsec}|{content_id}"}
        if self.raw:
            raw = path.with_suffix(".DNG" if upper else ".dng").name
            files[raw] = f"{self.image} raw|{self.origin}|{second}|{self.subsec}|{content_id}"
        if self.live:
            # The video is dated a few seconds after the still, so only the link keeps them as one.
            second = "" if self.second is None else self.second + 3
            video = path.with_suffix(".MOV" if upper else ".mov").name
            files[video] = f"{self.image} video|{self.origin}|{second}||{content_id}"
        if self.edited:
            # The edit has the date of its photo, and no fraction of a second.
            second = "" if self.second is None else self.second
            files[edit_name(path)] = f"{self.image} edited|{self.origin}|{second}||"
        if self.edits is not None:
            files[path.with_suffix(".AAE" if upper else ".aae").name] = self.edits
        if "name" in self.tags:
            files[path.with_suffix(".xmp").name] = f"tags of {self.image}"
        if "file" in self.tags:
            files[f"{self.name}.xmp"] = f"tags of {self.image}"
        if "edit" in self.tags and self.edited:
            files[PurePath(edit_name(path)).with_suffix(".xmp").name] = f"tags of {self.image}"
        return files


def edit_name(path: PurePath) -> str:
    """Name the edited copy of ``path`` as the iPhone does, or as a run does."""
    number = path.stem.removeprefix("IMG_")
    if number.isdigit():
        return f"IMG_E{number}{path.suffix}"
    return f"{path.stem}_E{path.suffix}"


def date_name(second: int, copy: int) -> str:
    """Name a photo the way a run names one taken ``second`` seconds after START."""
    return f"{numbered(f'{START + timedelta(seconds=second):%Y%m%d_%H%M%S}', copy)}.heic"


def size_name(number: int, copy: int) -> str:
    """Name a photo the way a run names one without a date."""
    return f"{numbered(f'IMG_{number:04d}-{SIZE}', copy)}.heic"


@st.composite
def shots(draw: st.DrawFn, *, consistent: bool, dated: bool) -> Shot:
    """
    Make a photo with an iPhone name, or with a name and a copy number as an earlier run gives.

    With ``consistent`` such a name fits the photo's own date. Otherwise it can be any date, as
    after a photo's date was corrected by hand. Either name can be a HEIC or a JPEG, with its
    extension in either case. With ``dated`` every photo has a date.
    """
    # Few without a date, so most photos still share a second with another.
    second = draw(seconds if dated else st.none() | seconds | seconds)
    copy = draw(st.integers(0, 2))
    if draw(st.booleans()):
        name = f"IMG_{draw(st.integers(0, 9999)):04d}.HEIC"
    elif second is None and (consistent or draw(st.booleans())):
        name = size_name(draw(st.integers(0, 2)), copy)
    else:
        name = date_name(draw(seconds) if second is None or not consistent else second, copy)
    name = (
        PurePath(name).with_suffix(draw(st.sampled_from([".HEIC", ".heic", ".JPG", ".jpg"]))).name
    )
    image = draw(pictures)
    # A camera dates every RAW. Without a date nothing links it to the photo.
    raw = second is not None and draw(st.booleans())
    return Shot(
        name,
        origin=draw(origins),
        image=image,
        second=second,
        subsec=RAW_FRACTIONS[image] if raw else draw(fractions),
        live=draw(st.booleans()),
        raw=raw,
        edited=draw(st.booleans()),
        edits=draw(edits),
        tags=frozenset(draw(sidecars)),
    )


def folders(*, consistent: bool, dated: bool = False) -> st.SearchStrategy[list[Shot]]:
    """
    Make a folder of up to eight photos over a few seconds, so that names and copies collide often.

    No two photos share a stem, so no two of their files share a name.
    """
    return st.lists(
        shots(consistent=consistent, dated=dated),
        min_size=1,
        max_size=8,
        unique_by=lambda shot: PurePath(shot.name).stem.casefold(),
    )


@contextmanager
def scratch(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path]:
    """
    Give one example a folder of its own, under the run's base folder, and remove it afterwards.

    Hypothesis runs many examples in one test, so the test cannot take ``tmp_path``, which is made
    once per test. The base folder follows ``--basetemp``, so a run can choose the disk.
    """
    with tempfile.TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as folder:
        yield Path(folder)


def write(root: Path, shot_list: list[Shot]) -> None:
    """Write each file of each shot, with its image and its tags as its content."""
    for shot in shot_list:
        for name, content in shot.files().items():
            (root / name).write_text(content)


def media(path: Path) -> Media:
    """Read a file's tags back from its content: an .AAE and an .XMP have none of their own."""
    if path.suffix.lower() in {".aae", ".xmp"}:
        return Media(path.name)
    _, origin, second, subsec, content_id = path.read_text().split("|")
    return Media(
        path.name,
        make="Apple" if origin == "Apple" else None,
        user_comment="Screenshot" if origin == "Screenshot" else None,
        content_id=content_id or None,
        taken=START + timedelta(seconds=int(second)) if second else None,
        subsec=subsec,
        size=SIZE,
    )


def sort(root: Path, layout: Layout) -> tuple[list[Group], list[Action]]:
    """Plan and carry out one run over the files directly in ``root``."""
    files = {path.name: media(path) for path in sorted(root.iterdir()) if path.is_file()}
    groups = group(files)
    actions = plan(
        root,
        media=files,
        groups=groups,
        kinds=kinds([each.master for each in groups], files),
        layout=layout,
        same=lambda first, second: image(first) == image(second),
        delete_lrf=False,
    )
    for action in actions:
        carry_out(root, action)
    return groups, actions


def image(path: Path) -> str:
    """Read the image a file holds, leaving its tags out, or the whole of a sidecar."""
    return path.read_text().split("|")[0]


def images(root: Path) -> set[str]:
    """Collect the image of every file under ``root``."""
    return {image(path) for path in root.rglob("*") if path.is_file()}


def landing(source: PurePath, actions: list[Action]) -> PurePath:
    """Give the place that holds the content of ``source`` after the run."""
    for action in actions:
        if action.source != source:
            continue
        match action:
            case Move(_, target):
                return target
            case Drop(_, reason):
                return PurePath(reason.removeprefix("a copy of "))
            case Keep():
                return source
    return source


@given(stem=stems, size=sizes, number=st.integers(0, 2000))
def test_an_undated_name_gives_itself_back(stem: str, size: str, number: int) -> None:
    """A size and a copy number from an earlier run come off before the name is made again."""
    first = new_stem(Media(f"{stem}.png", size=size))
    assert first is not None
    assert new_stem(Media(f"{numbered(first, number)}.png", size=size)) == first


@given(shot_list=folders(consistent=True))
def test_a_second_run_in_place_changes_nothing(
    tmp_path_factory: pytest.TempPathFactory, shot_list: list[Shot]
) -> None:
    """Every name the first run gives is the name the second run would give."""
    with scratch(tmp_path_factory) as root:
        write(root, shot_list)
        sort(root, Layout(by_date=False))
        assert sort(root, Layout(by_date=False))[1] == []


@given(shot_list=folders(consistent=False))
def test_a_third_run_in_place_changes_nothing(
    tmp_path_factory: pytest.TempPathFactory, shot_list: list[Shot]
) -> None:
    """
    Two files that each hold the other's name leave a copy number behind for a second run to tidy.

    Freeing either name first would take a temporary name, so the first run gives a copy number
    instead.
    """
    with scratch(tmp_path_factory) as root:
        write(root, shot_list)
        sort(root, Layout(by_date=False))
        sort(root, Layout(by_date=False))
        assert sort(root, Layout(by_date=False))[1] == []


@given(shot_list=folders(consistent=False), rename=st.booleans(), by_date=st.booleans())
def test_no_image_is_lost(
    tmp_path_factory: pytest.TempPathFactory,
    shot_list: list[Shot],
    *,
    rename: bool,
    by_date: bool,
) -> None:
    """Only a copy is deleted, so each image and each set of edits is still there at least once."""
    with scratch(tmp_path_factory) as root:
        write(root, shot_list)
        before = images(root)
        sort(root, Layout(rename=rename, by_date=by_date))
        assert images(root) == before


@given(shot_list=folders(consistent=False), rename=st.booleans(), by_date=st.booleans())
def test_a_group_moves_as_one(
    tmp_path_factory: pytest.TempPathFactory,
    shot_list: list[Shot],
    *,
    rename: bool,
    by_date: bool,
) -> None:
    """
    Each follower lands beside the place that holds its photo, under the photo's name.

    When the photo has to stay where it is, each follower stays too.
    """
    with scratch(tmp_path_factory) as root:
        write(root, shot_list)
        groups, actions = sort(root, Layout(rename=rename, by_date=by_date))
        for each in groups:
            master = PurePath(each.master)
            place = landing(master, actions)
            stays = Keep in [type(action) for action in actions if action.source == master]
            for follower in each.followers:
                source = PurePath(follower.name)
                suffix = source.suffix.lower()
                beside = place.with_name(
                    f"{place.stem}{follower.tag}{suffix}" if rename else follower.name
                )
                assert landing(source, actions) == (source if stays else beside), (follower, place)


@given(shot_list=folders(consistent=False, dated=True), rename=st.booleans())
def test_a_second_import_deletes_only_copies(
    tmp_path_factory: pytest.TempPathFactory, shot_list: list[Shot], *, rename: bool
) -> None:
    """
    The same files imported again are all copies of what the first import sorted.

    A photo without a date can stay in the import folder, where a second import overwrites it, so
    every photo here has one. A photo that the first import left where it was stays again, with its
    followers.
    """
    with scratch(tmp_path_factory) as root:
        write(root, shot_list)
        _, first = sort(root, Layout(rename=rename))
        kept = {action.source for action in first if isinstance(action, Keep)}
        sorted_files = sorted(root.rglob("*"))
        write(root, shot_list)
        _, actions = sort(root, Layout(rename=rename))
        assert all(
            isinstance(action, Drop) or (isinstance(action, Keep) and action.source in kept)
            for action in actions
        )
        assert sorted(root.rglob("*")) == sorted_files
