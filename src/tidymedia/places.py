"""
Which file holds each name, as the plan grows.

The plan is made before any file moves, so the disk alone does not say whether a name is free. A
file on disk holds its name until the run plans it. Once it is planned to move away or to go, its
name is free: the steps run in the planned order, so the file is gone before the next one arrives.

macOS compares names without case, and Linux minds case. A planned name is compared without case,
which is safe on both: on Linux it can treat two names as one, and then a photo takes a copy number
it did not need. A name on disk means the file that the disk itself finds under it.
"""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePath
lazy from collections.abc import Iterable

from tidymedia.naming import split_number, split_tag


@dataclass(frozen=True, slots=True)
class Holder:
    """The file whose content holds a name."""

    path: Path
    stays: bool
    """Whether the file is still there after the run, so a copy of it can go."""


class Places:
    """Every name under the folder being sorted, on disk or planned."""

    def __init__(self, root: Path, names: Iterable[str]) -> None:
        """Start from the disk, before the run plans any of the files it sorts, ``names``."""
        self.root = root
        self._sources = frozenset(PurePath(name) for name in names)
        self._unplanned = set(self._sources)
        self._gone: set[PurePath] = set()
        # The source of every planned place, by the place without case.
        self._taken: dict[str, PurePath] = {}
        # Every folder that holds a planned place, which the run makes if it is not there.
        self._folders: set[str] = set()
        # The names in each folder on disk, by the name without case. Read once: planning changes
        # no folder, and a month folder can hold thousands of photos.
        self._listings: dict[PurePath, dict[str, list[str]]] = {}
        # The copy numbers in use for each name, on disk or planned.
        self._numbers: defaultdict[str, set[int]] = defaultdict(set)
        # The places that differ only in their tag and extension, on disk or planned.
        self._namesakes: defaultdict[str, set[PurePath]] = defaultdict(set)

    def awaits(self, source: PurePath, place: PurePath) -> bool:
        """Tell whether another file of this run holds ``place`` and is not planned yet."""
        entry = self._entry(place)
        return entry != source and entry in self._unplanned

    def holder(self, source: PurePath, place: PurePath) -> Holder | None:
        """Give the file that holds ``place`` when ``source`` arrives, or ``None`` if it is free."""
        if place == source:
            # A file that keeps its name shares it with none, only with a name in another case.
            return None
        key = _key(place)
        if (planned := self._taken.get(key)) is not None:
            return Holder(self.root / planned, stays=True)
        if key in self._folders:
            return Holder(self.root / place, stays=False)
        entry = self._entry(place)
        if entry is None or entry == source or entry in self._gone:
            return None
        # A file this run may still move, a link or a folder is no original to delete a copy for.
        path = self.root / entry
        regular = path.is_file() and not path.is_symlink()
        return Holder(path, stays=regular and entry not in self._sources)

    def is_at(self, source: PurePath, place: PurePath) -> bool:
        """Tell whether ``source`` has the name ``place`` already, in this case or in another."""
        return self._entry(place) == source

    def blocker(self, folder: PurePath) -> PurePath | None:
        """
        Give the part of ``folder`` where no folder can be made: a file, or a link to nothing.

        A file named ``2026`` or ``others`` in the folder being sorted is one, until the run plans
        to move it away. So is a file that the run plans to put there.
        """
        for part in reversed([folder, *folder.parents][:-1]):
            if _key(part) in self._taken:
                return part
            entry = self._entry(part)
            if entry is None or entry in self._gone:
                continue
            if not (self.root / entry).is_dir():
                return part
        return None

    def later_numbers(self, place: PurePath, number: int) -> list[int]:
        """List the copy numbers of ``place`` after ``number`` that are in use, in order."""
        self._listing(place.parent)
        return sorted(each for each in self._numbers[_key(place)] if each > number)

    def namesakes(self, place: PurePath) -> list[PurePath]:
        """List the places in use, now or before the run, that differ in the tag or extension."""
        self._listing(place.parent)
        return sorted(self._namesakes[_untagged(place)])

    def take(self, source: PurePath, place: PurePath) -> None:
        """Plan ``source`` at ``place``, which can be where it is."""
        if place != source:
            self.leave(source)
        self._unplanned.discard(source)
        # A file that keeps its name can share it, but for the case, with one planned before it.
        self._taken.setdefault(_key(place), source)
        self._folders.update(_key(folder) for folder in place.parents)
        self._note(place)

    def leave(self, source: PurePath) -> None:
        """Plan ``source`` to leave its name, for another place or for good."""
        self._unplanned.discard(source)
        self._gone.add(source)

    def _entry(self, place: PurePath) -> PurePath | None:
        """
        Give the file on disk under ``place``, by the name the disk lists it under.

        A disk that ignores case finds ``a.HEIC`` under ``a.heic``. A disk that minds case can hold
        both.
        """
        if not (self.root / place).exists(follow_symlinks=False):
            return None
        names = self._listing(place.parent).get(place.name.casefold(), [])
        return place if place.name in names or not names else place.with_name(names[0])

    def _listing(self, folder: PurePath) -> dict[str, list[str]]:
        """Give the names on disk in ``folder``: none for a folder that is not there."""
        if folder not in self._listings:
            names: dict[str, list[str]] = {}
            path = self.root / folder
            for each in path.iterdir() if path.is_dir() else ():
                names.setdefault(each.name.casefold(), []).append(each.name)
                self._note(folder / each.name)
            self._listings[folder] = names
        return self._listings[folder]

    def _note(self, place: PurePath) -> None:
        self._namesakes[_untagged(place)].add(place)
        stem, number = split_number(place.stem)
        if number:
            self._numbers[_key(place.parent / f"{stem}{place.suffix}")].add(number)


def _key(place: PurePath) -> str:
    return str(place).casefold()


def _untagged(place: PurePath) -> str:
    stem, _ = split_tag(place.stem)
    return _key(place.parent / stem)
