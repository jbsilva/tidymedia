"""Carry out a plan, and say what each step does."""

import errno
lazy from pathlib import Path, PurePath

from tidymedia.errors import ConflictError
from tidymedia.models import Drop, Keep, Move
lazy from tidymedia.models import Action


def describe(action: Action) -> str:
    """Say what ``action`` does, in one line."""
    match action:
        case Move(source, target):
            return f"{source} -> {target}"
        case Drop(source, reason):
            return f"{source}: {reason}, removed"
        case Keep(source, reason):
            return f"{source}: {reason}"


def carry_out(root: Path, action: Action) -> None:
    """
    Move or delete one file under ``root`` as planned.

    A target that holds another file by now stops the run rather than overwrite it. The plan treats
    every file on disk as taken, so only a file that appeared after planning can do that. A link
    counts as a file, even one that points nowhere.
    """
    match action:
        case Move(source, target):
            origin, destination = root / source, root / target
            if _taken(root, source, target):
                msg = f"{target} appeared after planning; {source} was not moved"
                raise ConflictError(msg)
            destination.parent.mkdir(parents=True, exist_ok=True)
            _move(origin, destination)
        case Drop(source):
            (root / source).unlink()
        case Keep():
            pass


def _move(origin: Path, destination: Path) -> None:
    """
    Rename a file, or copy and delete it when a link leads the date folder to another disk.

    ``Path.move`` does both, but it takes a new name that differs only in case for the same file.
    """
    try:
        origin.rename(destination)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        origin.move(destination)


def _taken(root: Path, source: PurePath, target: PurePath) -> bool:
    """
    Tell whether ``target`` holds a file other than ``source`` itself.

    A disk that ignores case finds ``a.HEIC`` under ``a.heic``, and lists it only under the first.
    """
    destination = root / target
    if not destination.exists(follow_symlinks=False):
        return False
    if str(source).casefold() != str(target).casefold():
        return True
    return any(each.name == target.name for each in destination.parent.iterdir())
