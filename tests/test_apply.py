"""Carrying out a plan."""

import errno
from pathlib import Path, PurePath

import pytest

from tidymedia.apply import carry_out, describe
from tidymedia.errors import ConflictError
from tidymedia.models import Drop, Keep, Move


def test_describe_says_what_each_action_does() -> None:
    """One line each, the way the run prints them."""
    a = PurePath("a.HEIC")
    assert describe(Move(a, PurePath("2026/12/b.heic"))) == "a.HEIC -> 2026/12/b.heic"
    assert describe(Drop(a, "a copy of b.heic")) == "a.HEIC: a copy of b.heic, removed"
    assert describe(Keep(a, "not moved, b exists")) == "a.HEIC: not moved, b exists"


def test_carry_out_moves_into_new_folders_and_deletes(tmp_path: Path) -> None:
    """The date folders appear as the first file moves into them."""
    for name in ["a.HEIC", "b.HEIC", "c.HEIC"]:
        (tmp_path / name).write_text(name)
    for action in [
        Move(PurePath("a.HEIC"), PurePath("2026/12/a.heic")),
        Drop(PurePath("b.HEIC"), "a copy"),
        Keep(PurePath("c.HEIC"), "not moved"),
    ]:
        carry_out(tmp_path, action)
    assert sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*.*")) == [
        "2026/12/a.heic",
        "c.HEIC",
    ]


def test_carry_out_renames_a_file_to_another_case(tmp_path: Path) -> None:
    """On a disk that ignores case the target exists, and it is the file itself."""
    (tmp_path / "a.HEIC").write_text("a")
    carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("a.heic")))
    assert [p.name for p in tmp_path.iterdir()] == ["a.heic"]


def test_carry_out_never_replaces_a_file_that_differs_only_in_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A disk that minds case lists both names, and then the target is another file."""
    (tmp_path / "a.HEIC").write_text("a")
    (tmp_path / "a.heic").touch()
    both = [tmp_path / "a.HEIC", tmp_path / "a.heic"]
    monkeypatch.setattr(Path, "iterdir", lambda _: iter(both))
    with pytest.raises(ConflictError, match="appeared after planning"):
        carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("a.heic")))


def test_carry_out_moves_to_another_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A link can lead the date folder to another disk, where a rename cannot go."""
    (tmp_path / "a.HEIC").write_text("a")

    def rename(source: Path, target: Path) -> None:
        raise OSError(errno.EXDEV, "Cross-device link", source, None, target)

    monkeypatch.setattr(Path, "rename", rename)
    carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("2026/12/a.heic")))
    assert not (tmp_path / "a.HEIC").exists()
    assert (tmp_path / "2026/12/a.heic").read_text() == "a"


def test_carry_out_reports_a_move_that_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any other error stops the run, and the file stays where it is."""
    (tmp_path / "a.HEIC").write_text("a")

    def rename(source: Path, target: Path) -> None:
        raise PermissionError(errno.EACCES, "Permission denied", source, None, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(PermissionError):
        carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("b.heic")))
    assert (tmp_path / "a.HEIC").exists()


def test_carry_out_never_overwrites_a_file_that_appeared(tmp_path: Path) -> None:
    """The plan found the name free; a file that turned up since is not replaced."""
    (tmp_path / "a.HEIC").write_text("a")
    (tmp_path / "b.heic").write_text("arrived late")
    with pytest.raises(ConflictError, match="appeared after planning"):
        carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("b.heic")))
    assert (tmp_path / "b.heic").read_text() == "arrived late"


@pytest.mark.parametrize("points_to", ["a.HEIC", "gone.heic"])
def test_carry_out_never_replaces_a_link_that_appeared(tmp_path: Path, points_to: str) -> None:
    """A link is a file of its own, even one to the source itself or to nothing."""
    (tmp_path / "a.HEIC").write_text("a")
    (tmp_path / "b.heic").symlink_to(points_to)
    with pytest.raises(ConflictError, match="appeared after planning"):
        carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("b.heic")))
    assert (tmp_path / "b.heic").is_symlink()


def test_carry_out_never_moves_onto_a_hard_link_of_the_source(tmp_path: Path) -> None:
    """Renaming onto it would do nothing at all, and the run would say the file moved."""
    (tmp_path / "a.HEIC").write_text("a")
    (tmp_path / "b.heic").hardlink_to(tmp_path / "a.HEIC")
    with pytest.raises(ConflictError, match="appeared after planning"):
        carry_out(tmp_path, Move(PurePath("a.HEIC"), PurePath("b.heic")))
