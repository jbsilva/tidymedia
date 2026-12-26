"""
The files that belong to a photo, and the photo each one belongs to.

A follower moves with its photo and takes the photo's new name:

- ``IMG_1234.MOV`` is the video of the Live Photo ``IMG_1234.HEIC`` when the two share Apple's
  ``ContentIdentifier``. It is dated about three seconds after the still, so on its own date it
  would land under another name.
- ``IMG_E1234.HEIC`` is the edited photo, ``IMG_1234.AAE`` the edits, and ``IMG_O1234.AAE`` the
  camera's own adjustments. Once renamed they are ``X_E.heic``, ``X.aae`` and ``X_O.aae``.
- ``IMG_1234.JPG`` is the JPEG a camera wrote beside the RAW ``IMG_1234.CR3`` when the two share
  their camera and their moment. On its own it could take the name of another photo's RAW.
- A Canon ``.CPF``, and a DJI ``.SRT`` or ``.LRF``, belong to the ``.MP4`` or the ``.MOV`` of the
  same name.
- ``IMG_1234.xmp``, as Lightroom names it, or ``IMG_1234.CR3.xmp``, as darktable does, holds the
  tags of the photo in its name.

Two photos can share a number: a screenshot and a camera photo, after the counter wraps. An edit
goes with the photo of its own kind and never with one of another kind, an ``.AAE`` goes with its
edit, and the camera's adjustments go with the camera's photo. An edit whose photo is gone stands in
for it. Names match in any case.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePath
lazy from collections.abc import Mapping

from tidymedia.models import Follower, Group, Kind
from tidymedia.naming import split_tag
from tidymedia.triage import own_kind
lazy from tidymedia.models import Media


EDITS = ".aae"
CLIP = ".mp4"
CLIP_SIDECARS = frozenset({".cpf", ".srt", ".lrf"})
LIVE_VIDEO = ".mov"
XMP = ".xmp"
VIDEOS = frozenset(
    {
        *(CLIP, LIVE_VIDEO, ".m4v", ".3gp", ".avi", ".mkv", ".webm"),
        *(".mpg", ".mpeg", ".mts", ".m2ts", ".insv"),
    }
)
RAWS = frozenset(
    {
        *(".dng", ".crw", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".sr2", ".srw"),
        *(".raf", ".rw2", ".rwl", ".orf", ".pef", ".x3f", ".3fr", ".iiq", ".gpr"),
    }
)
PHOTOS = RAWS | {
    *(".heic", ".heif", ".hif", ".jpg", ".jpeg", ".png", ".gif", ".webp"),
    *(".avif", ".jxl", ".bmp", ".tif", ".tiff", ".insp"),
}
"""
The photos an iPhone's library or a camera's card can hold, a camera's RAW files among them.

Any other file is no photo to follow. An unknown extension leaves a follower alone, which is safer
than a wrong link.
"""

SIDECARS = CLIP_SIDECARS | {EDITS, XMP}
"""
The files that hold no photo or video of their own, and only go with one.

A DJI ``.LRF`` is a video, but only a small copy of its clip.
"""

SORTED = PHOTOS | VIDEOS | SIDECARS
"""
The files a run touches.

A document can carry a date too, and nobody who sorts photos wants it renamed, so any other file
stays as it is.
"""

_IPHONE_NAME = re.compile(r"(IMG_)([EO])(\d.*)", re.IGNORECASE | re.DOTALL)


def group(media: Mapping[str, Media]) -> list[Group]:
    """
    Group every file with its followers.

    A file with nothing to follow is a group of its own. So is a follower that would take the same
    name as another follower of its photo: nothing says which of the two belongs there.
    """
    linker = _Linker(media)
    links = linker.link()
    links = _without_doubles({name: _leader(name, links) for name in links})
    # An .XMP goes where its photo goes, so it comes after every photo has its group.
    links = _without_doubles(links | linker.link_tags(links))
    followers: defaultdict[str, list[Follower]] = defaultdict(list)
    for name, (master, tag) in sorted(links.items()):
        followers[master].append(Follower(name, tag))
    return [Group(name, tuple(followers[name])) for name in sorted(media) if name not in links]


@dataclass(frozen=True, slots=True)
class _Name:
    """What the name of a file says: the stem of its photo, its tag, its extension."""

    stem: str
    """In lower case, as names match in any case."""

    tag: str
    suffix: str
    """In lower case, with its dot."""

    @classmethod
    def of(cls, name: str) -> _Name:
        """
        Read a file's name.

        A tag counts only where the camera or a run puts it: ``_O`` on an .AAE and ``_E`` on a
        photo or a video. The edits to a photo are in the .AAE of the photo's own name, and a clip's
        sidecar carries the clip's whole name, whatever it ends in.
        """
        path = PurePath(name)
        suffix = path.suffix.lower()
        if match := _IPHONE_NAME.fullmatch(path.stem):
            stem, tag = match[1] + match[3], f"_{match[2].upper()}"
        else:
            stem, tag = split_tag(path.stem)
        if (tag == "_E" and suffix not in PHOTOS | VIDEOS) or (tag == "_O" and suffix != EDITS):
            stem, tag = path.stem, ""
        return cls(stem.casefold(), tag, suffix)


type _Links = dict[str, tuple[str, str]]
"""Each follower's photo and tag, by the follower's name."""


class _Linker:
    """The files of one folder, and the photo that each follower among them belongs to."""

    def __init__(self, media: Mapping[str, Media]) -> None:
        self._media = media
        self._names = {name: _Name.of(name) for name in sorted(media)}
        # The photos and videos that can lead a group, by stem. A video may still be a Live one.
        self._leaders: defaultdict[str, list[str]] = defaultdict(list)
        for name, parsed in self._names.items():
            if not parsed.tag and parsed.suffix in PHOTOS | VIDEOS:
                self._leaders[parsed.stem].append(name)
        # The photos that were edited, by stem. An edit whose photo is gone stands in for it.
        self._edited: defaultdict[str, list[str]] = defaultdict(list)
        # The photos and videos by whole name, and by the name without its extension.
        self._whole: defaultdict[str, list[str]] = defaultdict(list)
        for name, parsed in self._names.items():
            if parsed.suffix in PHOTOS | VIDEOS:
                self._whole[name.casefold()].append(name)
                self._whole[PurePath(name).stem.casefold()].append(name)

    def link(self) -> _Links:
        """Link each follower to its photo."""
        links: _Links = {}
        for name, parsed in sorted(self._names.items(), key=lambda each: _turn(each[1])):
            photo = self._photo(name, parsed, links)
            if photo is not None:
                # An edit that stands in for its photo is named as one, and so is what follows it.
                links[name] = (photo, "" if self._names[photo].tag else parsed.tag)
            if parsed.tag and parsed.suffix != EDITS:
                self._edited[parsed.stem].append(photo or name)
                if photo is None:
                    # Once renamed, its .AAE has the edit's whole name.
                    self._edited[PurePath(name).stem.casefold()].append(name)
        return links

    def link_tags(self, links: _Links) -> _Links:
        """Link each .XMP to the photo that leads its group, by the final ``links`` of the rest."""
        found = {name: self._tagged(name, links) for name in self._names if _is_xmp(name)}
        return {name: link for name, link in found.items() if link is not None}

    def _tagged(self, name: str, links: _Links) -> tuple[str, str] | None:
        """
        Find the photo that leads the group an .XMP belongs to, and the tag the .XMP takes there.

        A name with the photo's extension in it, ``IMG_1234.CR3.xmp``, says which file is meant.
        ``IMG_1234.xmp`` is the photo's when a video has the same name, as the programs that write
        one for a video put the extension in. When photos of two groups have the name, nothing says
        which one the tags are for.
        """
        stem = PurePath(name).stem
        named = self._whole[stem.casefold()]
        likely = [each for each in named if not self._is_video(each)] or named
        leaders = {links.get(each, (each, "")) for each in likely}
        if len({master for master, _ in leaders}) != 1:
            return None
        master, tag = min(leaders)
        whole = likely[0].casefold() == stem.casefold()
        return master, tag + PurePath(stem).suffix.lower() if whole else tag

    def _photo(self, name: str, parsed: _Name, links: _Links) -> str | None:
        """Find the photo that ``name`` follows, or give ``None`` when it stands alone."""
        if parsed.suffix == EDITS:
            return self._edited_photo(parsed, links)
        leaders = self._leaders_of(parsed)
        if parsed.suffix in CLIP_SIDECARS:
            clips = {self._names[each].suffix: each for each in leaders}
            return clips.get(CLIP) or clips.get(LIVE_VIDEO)
        if parsed.tag:
            # The edited video of a Live Photo goes with the still before a video of its number.
            original = self._still(name, leaders) or self._original(name, leaders)
            if original is not None:
                return original
        if parsed.suffix == LIVE_VIDEO:
            # Without the original still, the edited one leads the Live Photo.
            return self._still(name, leaders + self._edited[parsed.stem])
        if parsed.suffix in PHOTOS - RAWS and not parsed.tag:
            return next((each for each in leaders if self._is_raw_of(each, name)), None)
        return None

    def _is_raw_of(self, raw: str, photo: str) -> bool:
        """Tell whether ``raw`` is the RAW file of the shot that ``photo`` shows."""
        first, second = self._media[raw], self._media[photo]
        return (
            self._names[raw].suffix in RAWS
            and first.taken is not None
            and (first.taken, first.subsec) == (second.taken, second.subsec)
            and first.make == second.make
            and self._can_be_one_shot(raw, photo)
        )

    def _can_be_one_shot(self, first: str, second: str) -> bool:
        """Tell whether two files agree on the ContentIdentifier, or one of them has none."""
        return len({self._media[each].content_id for each in (first, second)} - {None}) <= 1

    def _leaders_of(self, parsed: _Name) -> list[str]:
        """
        List the files that can lead ``parsed``, the likeliest first.

        One with the same extension comes first: a run gives two photos from one second one stem
        when their extensions differ, so ``X_E.heic`` is the edit of ``X.heic`` and not of
        ``X.dng``. After that a photo comes before a video.
        """

        def unlike(leader: str) -> tuple[bool, bool, str]:
            suffix = self._names[leader].suffix
            return (suffix != parsed.suffix, suffix in VIDEOS, suffix)

        return sorted(self._leaders[parsed.stem], key=unlike)

    def _still(self, name: str, photos: list[str]) -> str | None:
        """Find the still of the shot that ``name`` is from: the one with its ContentIdentifier."""
        content_id = self._media[name].content_id
        if content_id is None:
            return None
        return next(
            (
                each
                for each in photos
                if not self._is_video(each) and self._media[each].content_id == content_id
            ),
            None,
        )

    def _original(self, edit: str, leaders: list[str]) -> str | None:
        """
        Pick the photo an edit belongs to: the first of its own kind, or else the first of no kind.

        An edit whose kind its tags do not say prefers a photo of no kind too, and takes any photo
        after that. A video is edited into a video, and a photo into a photo. The files of one shot
        never carry two identifiers.
        """
        leaders = [
            each
            for each in leaders
            if self._is_video(each) == self._is_video(edit) and self._can_be_one_shot(each, edit)
        ]
        kind = self._kind(edit)
        same = [each for each in leaders if self._kind(each) is kind]
        rest = [each for each in leaders if kind is None or self._kind(each) is None]
        return next(iter(same + rest), None)

    def _edited_photo(self, parsed: _Name, links: _Links) -> str | None:
        """
        Find the photo an .AAE belongs to.

        The edits go with the photo that was edited, or with the edit itself when that photo is not
        there. Without an edit they go with the photo of their stem. When such photos are of two
        groups by ``links``, and their tags do not give them all one kind, nothing says which one
        the edits are for.

        The camera's adjustments go only with a photo that says it is the camera's. The edited one
        comes first, as the camera writes them only for a photo that was edited.
        """
        leaders = self._leaders_of(parsed)
        edited = self._edited[parsed.stem]
        if parsed.tag:
            likely = [each for each in edited if each in leaders] + leaders
            return next((each for each in likely if self._kind(each) is Kind.CAMERA), None)
        likely = edited or leaders
        kinds = {self._kind(each) for each in likely}
        masters = {_leader(each, links)[0] if each in links else each for each in likely}
        clear = len(masters) == 1 or (len(kinds) == 1 and None not in kinds)
        return likely[0] if clear else None

    def _kind(self, name: str) -> Kind | None:
        return own_kind(self._media[name])

    def _is_video(self, name: str) -> bool:
        return self._names[name].suffix in VIDEOS


def _is_xmp(name: str) -> bool:
    return PurePath(name).suffix.lower() == XMP


def _turn(parsed: _Name) -> int:
    """Put the videos after the stills and the .AAE files last, as each can follow one before it."""
    return 2 if parsed.suffix == EDITS else int(parsed.suffix in VIDEOS)


def _leader(name: str, links: _Links) -> tuple[str, str]:
    """
    Follow ``name`` to the photo that leads its group, and give the tag it takes there.

    An edit or an .AAE can follow the video of a Live Photo, which follows the still, which can
    follow its RAW in turn. Each of those has the name of the one it follows, so the tag stays the
    same.
    """
    master, tag = links[name]
    while master in links:
        master, _ = links[master]
    return master, tag


def _without_doubles(links: _Links) -> _Links:
    """Leave out each follower that would take a name an earlier one takes."""
    taken: set[tuple[str, str, str]] = set()
    kept: _Links = {}
    for name, (master, tag) in sorted(links.items()):
        spot = (master, tag, PurePath(name).suffix.lower())
        if spot not in taken:
            kept[name] = (master, tag)
        taken.add(spot)
    return kept
