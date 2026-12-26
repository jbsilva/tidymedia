"""
``tidymedia``: sort photos and videos into date folders, with everything that belongs to them.

Each file is named for the moment it was taken, ``YYYYMMDD_HHMMSS``, and filed under ``YYYY/MM``.
The video of a Live Photo, an edited photo and its .AAE files, and a clip's .CPF, .SRT or .LRF go
with their photo and take its name. A file with no date keeps its name, with its image size added.

A folder that holds photos from an iPhone camera is an iPhone import, as Image Capture copies one.
Screenshots go to screenshots/, the copies the Canon and Insta360 apps put on the phone go to
camera-copies/, and the rest from other apps goes to others/.

Only the photos, the videos and their sidecar files directly in the folder move. Any other file
stays as it is. A copy of a file already there is deleted.
"""

import sys
from pathlib import Path
from typing import Annotated
lazy from collections.abc import Callable

from cyclopts import App, Parameter
from rich.console import Console
lazy from cyclopts.types import ExistingDirectory

from tidymedia import __version__, exiftool
from tidymedia.apply import carry_out, describe
from tidymedia.errors import TidymediaError
from tidymedia.followers import SORTED, group
from tidymedia.models import Drop, Keep, Layout, Move
from tidymedia.plan import plan
from tidymedia.triage import kinds
lazy from tidymedia.models import Action


# Every flag only switches something on, so no --no-flag form is offered.
app = App(
    name="tidymedia",
    version=__version__,
    help=__doc__,
    default_parameter=Parameter(negative=()),
)

# markup off because a file name can hold square brackets, which rich would read as style tags.
# soft_wrap off-loads wrapping to the terminal, so a long path stays one line in the scrollback.
out = Console(markup=False, highlight=False, soft_wrap=True)
err = Console(markup=False, highlight=False, soft_wrap=True, stderr=True)


@app.default
def sort(
    directory: ExistingDirectory = Path(),
    /,
    *,
    keep_names: bool = False,
    in_place: bool = False,
    dry_run: Annotated[bool, Parameter(name=["--dry-run", "-n"])] = False,
    delete_lrf: bool = False,
) -> int:
    """
    Sort the photos and videos in a folder.

    Parameters
    ----------
    directory
        The folder to sort. The current one by default.
    keep_names
        File each photo under its date folder, and keep its name.
    in_place
        Rename each photo for its date, and keep it in the folder. In an iPhone import only the
        camera's photos stay, and the rest still go to the folders of their kinds.
    dry_run
        Print what would happen, and change nothing.
    delete_lrf
        Delete the low-resolution .LRF copy a DJI camera writes beside each clip.
    """
    layout = Layout(rename=not keep_names, by_date=not in_place)
    try:
        root = directory.resolve()
        with exiftool.Hasher() as hasher:
            actions = _plan(root, layout, same=hasher.same, delete_lrf=delete_lrf)
        # Each line follows its step, so a run that stops halfway lists only what it did.
        for action in actions:
            if not dry_run:
                carry_out(root, action)
            _say(err if isinstance(action, Keep) else out, describe(action))
    except (TidymediaError, OSError) as error:
        _say(err, f"tidymedia: {error}")
        return 1
    out.print(_summary(actions, dry_run=dry_run))
    return 0


def main(argv: list[str] | None = None) -> None:
    """Console entry point: run the command over the given arguments, or over the real ones."""
    app(sys.argv[1:] if argv is None else argv)


def _say(console: Console, text: str) -> None:
    """
    Print one line, with an escape for each byte of a file name that is not UTF-8.

    Linux allows such a name. Printing it as it is would raise after the file moved, and stop the
    run halfway.
    """
    console.print(text.encode(errors="backslashreplace").decode())


def _plan(
    root: Path, layout: Layout, *, same: Callable[[Path, Path], bool], delete_lrf: bool
) -> list[Action]:
    """Read the folder's files and plan where each goes."""
    names = sorted(path.name for path in root.iterdir() if _sortable(path))
    media = exiftool.read(root, names)
    groups = group(media)
    return plan(
        root,
        media=media,
        groups=groups,
        kinds=kinds([each.master for each in groups], media),
        layout=layout,
        same=same,
        delete_lrf=delete_lrf,
    )


def _sortable(path: Path) -> bool:
    """Leave out folders, links, hidden files, and all that is no photo, video or sidecar."""
    return (
        path.suffix.lower() in SORTED
        and not path.name.startswith(".")
        and path.is_file()
        and not path.is_symlink()
    )


def _summary(actions: list[Action], *, dry_run: bool) -> str:
    moved = sum(isinstance(action, Move) for action in actions)
    removed = sum(isinstance(action, Drop) for action in actions)
    kept = sum(isinstance(action, Keep) for action in actions)
    line = f"{moved} moved, {removed} removed, {kept} left in place."
    return f"{line} Dry run: nothing was changed." if dry_run else line


if __name__ == "__main__":  # pragma: no cover - module entry point, not exercised by tests
    main()
