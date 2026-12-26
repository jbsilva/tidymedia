"""The command, with exiftool replaced by the tags each test gives."""

import runpy
import sys
from pathlib import PurePath
lazy from pathlib import Path

import pytest
from helpers import files, photo

from tidymedia import (
    __version__,
    exiftool,
    main as main_module,
)
from tidymedia.errors import ExiftoolError
from tidymedia.main import app, main
from tidymedia.models import Keep, Media, Move
lazy from tidymedia.models import Action


def tags(*media: Media) -> object:
    """
    Stand in for exiftool.read with fixed tags.

    A file not listed has none.
    """
    known = {item.name: item for item in media}
    return lambda _, names: {name: known.get(name, Media(name)) for name in names}


def sort(argv: list[str]) -> int:
    """Run the command and give its exit code instead of exiting."""
    return app(argv, result_action="return_value")


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make a folder with a photo, its edits, a hidden file and a subfolder, and tag them."""
    for name in ["IMG_0182.HEIC", "IMG_0182.AAE", ".DS_Store"]:
        (tmp_path / name).write_text(name)
    (tmp_path / "older").mkdir()
    monkeypatch.setattr(exiftool, "read", tags(photo("IMG_0182.HEIC")))
    monkeypatch.setattr(exiftool.Hasher, "same", lambda _, a, b: a.read_bytes() == b.read_bytes())
    return tmp_path


def test_sort_files_the_photo_and_its_edits(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hidden file stays, and the run says what it did."""
    assert sort([str(folder)]) == 0
    assert files(folder) == [
        ".DS_Store",
        "2026/12/20261213_121249.aae",
        "2026/12/20261213_121249.heic",
    ]
    assert capsys.readouterr().out.splitlines() == [
        "IMG_0182.HEIC -> 2026/12/20261213_121249.heic",
        "IMG_0182.AAE -> 2026/12/20261213_121249.aae",
        "2 moved, 0 removed, 0 left in place.",
    ]


def test_dry_run_changes_nothing(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The plan is printed, and every file stays."""
    assert sort([str(folder), "-n"]) == 0
    assert files(folder) == [".DS_Store", "IMG_0182.AAE", "IMG_0182.HEIC"]
    assert capsys.readouterr().out.endswith("Dry run: nothing was changed.\n")


def test_keep_names_moves_without_renaming(folder: Path) -> None:
    """Only the folder changes."""
    assert sort([str(folder), "--keep-names"]) == 0
    assert files(folder) == [".DS_Store", "2026/12/IMG_0182.AAE", "2026/12/IMG_0182.HEIC"]


def test_in_place_renames_without_moving(folder: Path) -> None:
    """Only the name changes."""
    assert sort([str(folder), "--in-place"]) == 0
    assert files(folder) == [".DS_Store", "20261213_121249.aae", "20261213_121249.heic"]


@pytest.mark.parametrize("name", ["contract.pdf", "icon.svg", "notes.txt", "Makefile", "a.json"])
def test_a_file_that_is_no_photo_or_video_stays(
    folder: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """A PDF carries a date and an SVG a size, and neither is renamed, in an import or not."""
    (folder / name).write_text(name)
    monkeypatch.setattr(exiftool, "read", tags(photo("IMG_0182.HEIC"), photo(name)))
    assert sort([str(folder)]) == 0
    assert name in files(folder)


def test_a_kept_file_is_reported_on_stderr(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """It needs attention, so it does not scroll by with the moves."""
    (folder / "2026" / "12").mkdir(parents=True)
    (folder / "2026" / "12" / "IMG_0182.HEIC").write_text("another photo")
    assert sort([str(folder), "--keep-names"]) == 0
    assert "not moved, 2026/12/IMG_0182.HEIC exists" in capsys.readouterr().err


def test_an_exiftool_failure_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The error is printed, and nothing moves."""
    (tmp_path / "a.JPG").write_text("a")

    def fail(root: Path, names: list[str]) -> dict[str, Media]:
        msg = "exiftool is not installed, or it is not on PATH"
        raise ExiftoolError(msg)

    monkeypatch.setattr(exiftool, "read", fail)
    assert sort([str(tmp_path)]) == 1
    assert capsys.readouterr().err.startswith("tidymedia: exiftool is not installed")


def test_a_name_that_is_not_utf8_never_stops_the_run(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Linux allows the name and macOS does not, so the plan stands in for the file."""
    odd = b"a\xff.jpg".decode(errors="surrogateescape")
    plan = [Move(PurePath(odd), PurePath("b.jpg")), Keep(PurePath(odd), "not moved")]
    monkeypatch.setattr(main_module, "plan", lambda *_, **__: plan)
    assert sort([str(folder), "--dry-run"]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("a\\udcff.jpg -> b.jpg\n")
    assert captured.err == "a\\udcff.jpg: not moved\n"


def test_main_runs_the_command_and_exits_with_its_code(folder: Path) -> None:
    """The entry point exits with the command's code."""
    with pytest.raises(SystemExit) as raised:
        main([str(folder), "--dry-run"])
    assert raised.value.code == 0


def test_a_run_that_stops_lists_only_what_it_did(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The second move finds its place taken, so only the first is printed."""
    (folder / "2026" / "12").mkdir(parents=True)
    real = main_module.carry_out

    def late_arrival(root: Path, action: Action) -> None:
        if isinstance(action, Move) and action.source.suffix == ".AAE":
            (root / action.target).write_text("arrived late")
        real(root, action)

    monkeypatch.setattr(main_module, "carry_out", late_arrival)
    assert sort([str(folder)]) == 1
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["IMG_0182.HEIC -> 2026/12/20261213_121249.heic"]
    assert "appeared after planning" in captured.err


@pytest.mark.parametrize("given", ["missing", "a.JPG"])
def test_a_directory_that_is_not_one_is_refused(tmp_path: Path, given: str) -> None:
    """The folder must exist, and be a folder."""
    (tmp_path / "a.JPG").write_text("a")
    with pytest.raises(SystemExit) as raised:
        sort([str(tmp_path / given)])
    assert raised.value.code


def test_a_run_from_a_deleted_folder_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The current folder is the default, and it can be gone by the time the command runs."""
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    assert sort([]) == 1
    assert capsys.readouterr().err.startswith("tidymedia: ")


def test_python_m_runs_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m tidymedia`` is the same command as ``tidymedia``."""
    monkeypatch.setattr(sys, "argv", ["tidymedia", "--version"])
    with pytest.raises(SystemExit) as raised:
        runpy.run_module("tidymedia", run_name="__main__")
    assert raised.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_delete_lrf_deletes_the_low_resolution_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flag reaches the plan: the clip and its .SRT move, and the .LRF goes."""
    for name in ["DJI_0002.MP4", "DJI_0002.SRT", "DJI_0002.LRF"]:
        (tmp_path / name).write_text(name)
    monkeypatch.setattr(exiftool, "read", tags(photo("DJI_0002.MP4", make="DJI")))
    monkeypatch.setattr(exiftool.Hasher, "same", lambda *_: False)
    assert sort([str(tmp_path), "--delete-lrf"]) == 0
    assert files(tmp_path) == ["2026/12/20261213_121249.mp4", "2026/12/20261213_121249.srt"]
    assert capsys.readouterr().out.splitlines()[-1] == "2 moved, 1 removed, 0 left in place."
