"""
Work out every move before any file moves.

A run plans first: where each file goes, its copy number, and whether it is a copy of a file that is
already there. Only the finished plan touches the disk, so a dry run shows what a real run does.

A group waits while a file that is not planned yet holds a name it wants. That file can move away,
and then its name is free. Files that each hold a name the other wants cannot wait for each other,
so the earlier one takes a copy number, as freeing a name first would take a temporary name.

A file is only deleted as a copy of one that stays: a file planned to stay where it is, or one on
disk that this run does not touch.

A group moves as one. A renamed photo takes the first copy number that is free for it and for each
of its followers, so a Live Photo's video never lands beside another photo's still. A photo is a
copy only when each of its followers can join the copy too, as a new file or as a copy of the one
there. Otherwise deleting the photo would leave a follower behind under the photo's old name, and
the next photo to take that name would adopt it.

Two photos can share a name when their extensions differ, but not when one of them has an edit or a
sidecar, such as ``X_E.jpg``, ``X.aae`` or ``X.xmp``. A second run could not tell whose it is, and
Lightroom would read the .XMP for either.
"""

from dataclasses import dataclass, field
from itertools import count
from pathlib import Path, PurePath
lazy from collections.abc import Callable, Iterable, Mapping

from tidymedia.followers import SIDECARS, XMP
from tidymedia.models import Drop, Keep, Kind, Layout, Move
from tidymedia.naming import date_folder, new_stem, numbered, split_tag
from tidymedia.places import Places
lazy from tidymedia.models import Action, Follower, Group, Media


type _Spot = tuple[PurePath, PurePath]
"""A file and the place it would take."""

type _Spots = list[_Spot]
"""Each file of a group, the photo first, and its place."""


def plan(  # noqa: PLR0913 - each argument is one input of the plan, and all are keywords
    root: Path,
    *,
    media: Mapping[str, Media],
    groups: Iterable[Group],
    kinds: Mapping[str, Kind] | None,
    layout: Layout,
    same: Callable[[Path, Path], bool],
    delete_lrf: bool,
) -> list[Action]:
    """
    Plan where every file in ``root`` goes.

    ``media`` holds every file the run sorts. ``kinds`` is ``None`` for a folder that is not an
    iPhone import. ``same`` tells whether two files hold the same image. With ``delete_lrf`` a DJI
    clip's low-resolution copy is deleted.
    """
    planner = _Planner(Places(root, media), media, kinds, layout, same, delete_lrf)
    pending = sorted(groups, key=lambda group: _when(media[group.master]))
    while pending:
        waiting = [group for group in pending if not planner.place(group)]
        if len(waiting) == len(pending):
            # Each holds a name another wants. The first goes as it stands, which frees its name.
            planner.place(waiting.pop(0), may_wait=False)
        pending = waiting
    return planner.actions


def _when(media: Media) -> tuple[bool, str, str, bool, str]:
    """
    Order by date, so of two photos in one second the earlier keeps the plain name.

    Of two copies of one moment, the one that already has its name goes first and keeps it.
    """
    taken = media.taken.isoformat() if media.taken is not None else ""
    named = new_stem(media) == media.stem
    return (media.taken is None, taken, media.subsec, not named, media.name)


@dataclass(frozen=True, slots=True)
class _Wish:
    """Where a group would go."""

    photo: PurePath
    followers: list[Follower]
    folder: PurePath
    stem: str | None
    """The photo's new name, or ``None`` when every file of the group keeps its own."""

    def spots(self, number: int) -> _Spots:
        """Give the place of each file under copy ``number``."""
        if self.stem is None:
            names = [self.photo.name, *(each.name for each in self.followers)]
            return [(PurePath(name), self.folder / name) for name in names]
        stem = numbered(self.stem, number)
        files = [(self.photo, ""), *((PurePath(each.name), each.tag) for each in self.followers)]
        return [(path, self.folder / f"{stem}{tag}{path.suffix.lower()}") for path, tag in files]


@dataclass(slots=True)
class _Planner:
    places: Places
    media: Mapping[str, Media]
    kinds: Mapping[str, Kind] | None
    layout: Layout
    same: Callable[[Path, Path], bool]
    delete_lrf: bool
    actions: list[Action] = field(default_factory=list)
    leads: dict[Path, Path] = field(default_factory=dict)
    """The photo that leads the group of each planned file, or the copy that its group joined."""

    def place(self, group: Group, *, may_wait: bool = True) -> bool:
        """
        Plan every file of the group, or give ``False`` when the group has to wait.

        A renamed group looks at each copy number in turn. One that keeps its names has only those,
        and stays where it is when any of them is taken.
        """
        wish = self._wish(group)
        blocker = self.places.blocker(wish.folder)
        if blocker is not None:
            if may_wait and self.places.awaits(wish.photo, blocker):
                return False
            self._stay(group, f"{blocker} is not a folder")
            return True
        for number in count() if wish.stem is not None else range(1):
            spots = wish.spots(number)
            if may_wait and self._awaits(wish, spots):
                return False
            if self._is_copy(wish, spots):
                self._join(spots)
                break
            if all(self._has_room(wish, spot, spots) for spot in spots):
                copy = self._later_copy(wish, number)
                if copy is None:
                    self._move(spots, self._lead(spots[0]))
                else:
                    self._join(copy)
                break
        else:
            taken = next(place for path, place in spots if self.places.holder(path, place))
            self._stay(group, f"{taken} exists")
            return True
        for each in group.followers:
            if self._goes(each):
                self._drop(PurePath(each.name), f"a low-resolution copy of {wish.photo}")
        return True

    def _wish(self, group: Group) -> _Wish:
        """Work out the folder and the name a group gets by its photo's date, size and kind."""
        media = self.media[group.master]
        kind = self.kinds[group.master] if self.kinds is not None else Kind.CAMERA
        folder, stem = PurePath(kind.value), None
        if kind is not Kind.APP_COPY:
            if self.layout.by_date:
                folder /= date_folder(media) or "."
            if self.layout.rename:
                stem = new_stem(media)
        followers = [each for each in group.followers if not self._goes(each)]
        return _Wish(PurePath(group.master), followers, folder, stem)

    def _goes(self, follower: Follower) -> bool:
        """Tell whether a follower is a low-resolution copy to delete."""
        return self.delete_lrf and PurePath(follower.name).suffix.lower() == ".lrf"

    def _awaits(self, wish: _Wish, spots: _Spots) -> bool:
        """Tell whether a file that is not planned yet holds one of the places, or a rival one."""
        return any(
            self.places.awaits(*each)
            for spot in spots
            for each in [spot, *self._rivals(wish, spot, spots)]
        )

    def _has_room(self, wish: _Wish, spot: _Spot, spots: _Spots) -> bool:
        """
        Tell whether a place is free, and no edit or sidecar would then be there for two photos.

        Beside a copy of the photo, the edits and sidecars that are there belong to the copy. So do
        the photos and videos of its group. One with the name of ``spot`` in another case, which a
        disk that minds case can hold, still takes that place.
        """
        if self.places.holder(*spot) is not None:
            return False
        rivals = [each for each in self._rivals(wish, spot, spots) if self.places.holder(*each)]
        if self.places.holder(*spots[0]) is not None:
            lead = self._lead(spots[0])
            name = spot[1].name.casefold()
            rivals = [
                each
                for each in rivals
                if self._lead(each) != lead
                and (each[1].name.casefold() == name or not _is_attached(each[1]))
            ]
        return not rivals

    def _lead(self, spot: _Spot) -> Path:
        """Give the photo that leads the group of the file in a place, or of the one going there."""
        holder = self.places.holder(*spot)
        path = holder.path if holder is not None else self.places.root / spot[0]
        return self.leads.get(path, path)

    def _rivals(self, wish: _Wish, spot: _Spot, spots: _Spots) -> _Spots:
        """
        Give the places where a file of another group would make it unclear whose an edit is.

        For an edit or a sidecar those are all the files of its name. For any other file they are
        the edits and sidecars of its name, and ``X.dng.xmp`` for ``X.dng``. A file that has its
        name already keeps it, so a second run changes nothing. A group that keeps its names has no
        other name to take.
        """
        source, place = spot
        if wish.stem is None or self.places.is_at(source, place):
            return []
        own = {each for _, each in spots}
        whole = place.with_name(f"{place.name}{XMP}")
        return [
            (source, other)
            for other in self.places.namesakes(place) + self.places.namesakes(whole)
            if (_is_attached(place) or _is_attached(other))
            and other not in own
            and not any(self.places.is_at(each, other) for each, _ in spots)
        ]

    def _is_copy(self, wish: _Wish, spots: _Spots) -> bool:
        """
        Tell whether the photo's place holds a copy of it that stays, with room for each follower.

        A follower also joins when its place holds a copy of it.
        """
        photo, *followers = spots
        return self._is_held_by_copy(*photo) and all(
            self._has_room(wish, spot, spots) or self._is_held_by_copy(*spot) for spot in followers
        )

    def _is_held_by_copy(self, source: PurePath, place: PurePath) -> bool:
        holder = self.places.holder(source, place)
        return (
            holder is not None
            and holder.stays
            and self.same(self.places.root / source, holder.path)
        )

    def _later_copy(self, wish: _Wish, number: int) -> _Spots | None:
        """
        Find a copy of the group under a copy number after ``number``.

        One deleted by hand leaves a gap, and the copy can sit past it. A photo that already has its
        name keeps it, so a second run changes nothing.
        """
        if wish.stem is None or self.places.is_at(*wish.spots(number)[0]):
            return None
        _, first = wish.spots(0)[0]
        later = map(wish.spots, self.places.later_numbers(first, number))
        return next((spots for spots in later if self._is_copy(wish, spots)), None)

    def _join(self, spots: _Spots) -> None:
        """Drop the photo as a copy of the one at its place, and each follower too if it is one."""
        lead = self._lead(spots[0])
        for source, place in spots:
            if self.places.holder(source, place) is None:
                self._move([(source, place)], lead)
            else:
                self._drop(source, f"a copy of {place}")

    def _move(self, spots: _Spots, lead: Path) -> None:
        """Plan each file at its place, in the group of ``lead``."""
        for source, place in spots:
            self.leads[self.places.root / source] = lead
            self.places.take(source, place)
            if place != source:
                self.actions.append(Move(source, place))

    def _drop(self, source: PurePath, reason: str) -> None:
        self.places.leave(source)
        self.actions.append(Drop(source, reason))

    def _stay(self, group: Group, reason: str) -> None:
        """Leave the photo and every follower where they are, a low-resolution copy too."""
        followers = [PurePath(each.name) for each in group.followers]
        self.actions.append(Keep(PurePath(group.master), f"not moved, {reason}"))
        self.actions += [Keep(each, f"stays with {group.master}") for each in followers]
        for path in [PurePath(group.master), *followers]:
            self.places.take(path, path)


def _is_attached(place: PurePath) -> bool:
    """Tell whether a file is an edit or a sidecar, which only its name ties to a photo."""
    return place.suffix.lower() in SIDECARS or bool(split_tag(place.stem)[1])
