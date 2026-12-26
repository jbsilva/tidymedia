"""Who holds each name, on disk and in the plan."""

from pathlib import Path, PurePath

import pytest
from helpers import put

from tidymedia.places import Holder, Places


A = PurePath("a.heic")
B = PurePath("b.heic")
C = PurePath("c.heic")


def test_a_file_of_the_run_holds_its_name_until_it_is_planned(tmp_path: Path) -> None:
    """Another file waits for the name, which is free once its holder is planned to go."""
    put(tmp_path, "a.heic", "a")
    places = Places(tmp_path, ["a.heic", "b.heic"])
    assert places.awaits(B, A)
    assert places.holder(B, A) == Holder(tmp_path / A, stays=False)
    places.leave(A)
    assert not places.awaits(B, A)
    assert places.holder(B, A) is None


def test_a_file_that_stays_is_waited_for_no_longer(tmp_path: Path) -> None:
    """It holds its name for good, so a copy of it can go."""
    put(tmp_path, "a.heic", "a")
    places = Places(tmp_path, ["a.heic", "b.heic"])
    places.take(A, A)
    assert not places.awaits(B, A)
    assert places.holder(B, A) == Holder(tmp_path / A, stays=True)


def test_a_file_never_waits_for_itself(tmp_path: Path) -> None:
    """Its own name is free for it."""
    put(tmp_path, "a.heic", "a")
    places = Places(tmp_path, ["a.heic"])
    assert not places.awaits(A, A)
    assert places.holder(A, A) is None


def test_a_planned_place_is_held_by_the_file_that_goes_there(tmp_path: Path) -> None:
    """The file is still under its old name while the run plans, so its content is read there."""
    put(tmp_path, "a.heic", "a")
    places = Places(tmp_path, ["a.heic", "b.heic"])
    places.take(A, C)
    assert places.holder(B, C) == Holder(tmp_path / A, stays=True)
    assert places.holder(B, PurePath("C.HEIC")) == Holder(tmp_path / A, stays=True)
    assert places.holder(B, A) is None


def test_a_file_the_run_does_not_sort_stays(tmp_path: Path) -> None:
    """Only a file is an original to delete a copy for: a link breaks, and a folder is no photo."""
    put(tmp_path, "2026/a.heic", "a")
    (tmp_path / "2026" / "link.heic").symlink_to("a.heic")
    (tmp_path / "2026" / "folder.heic").mkdir()
    places = Places(tmp_path, ["b.heic"])
    stays = {
        name: holder.stays
        for name in ["a", "link", "folder"]
        if (holder := places.holder(B, PurePath(f"2026/{name}.heic")))
    }
    assert stays == {"a": True, "link": False, "folder": False}


def test_a_folder_the_run_makes_holds_its_name(tmp_path: Path) -> None:
    """An undated file named 2026 cannot go to others/2026 after a picture went below it."""
    places = Places(tmp_path, ["a.heic", "2026"])
    places.take(A, PurePath("others/2026/12/a.heic"))
    holder = places.holder(PurePath("2026"), PurePath("others/2026"))
    assert holder is not None
    assert not holder.stays


def test_a_name_in_another_case_is_the_file_the_disk_finds(tmp_path: Path) -> None:
    """A disk that ignores case has one file here, and one that minds case has none of the name."""
    put(tmp_path, "a.HEIC", "a")
    places = Places(tmp_path, ["a.HEIC", "b.heic"])
    ignores_case = (tmp_path / "a.heic").exists()
    assert places.is_at(PurePath("a.HEIC"), A) == ignores_case
    assert places.awaits(B, A) == ignores_case


@pytest.fixture
def case_sensitive(tmp_path: Path) -> Path:
    """Give a folder on a disk that minds case, or skip where the disk ignores it, as macOS does."""
    (tmp_path / "a").touch()
    if (tmp_path / "A").exists():
        pytest.skip("the disk ignores case")
    return tmp_path


def test_a_file_that_leaves_frees_only_its_own_name(case_sensitive: Path) -> None:
    """Another file can hold the name in another case, and it stays."""
    put(case_sensitive, "a.HEIC", "leaves")
    put(case_sensitive, "a.heic", "stays")
    places = Places(case_sensitive, ["a.HEIC", "b.heic"])
    places.leave(PurePath("a.HEIC"))
    assert places.holder(B, PurePath("a.HEIC")) is None
    assert places.holder(B, A) == Holder(case_sensitive / A, stays=True)


def test_a_file_keeps_its_name_beside_one_in_another_case(case_sensitive: Path) -> None:
    """A photo planned at ``a.heic`` does not take the place of ``a.HEIC``."""
    put(case_sensitive, "a.HEIC", "stays")
    places = Places(case_sensitive, ["a.HEIC", "b.heic"])
    places.take(B, A)
    upper = PurePath("a.HEIC")
    assert places.holder(upper, upper) is None
    places.take(upper, upper)
    assert places.holder(C, A) == Holder(case_sensitive / B, stays=True)


def test_a_name_in_another_unicode_form_is_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MacOS finds a file under the composed and the decomposed form, and lists it under one."""
    put(tmp_path, "others/\u00e9.png", "a")
    listed = [tmp_path / "others" / "e\u0301.png"]
    monkeypatch.setattr(Path, "iterdir", lambda _: iter(listed))
    places = Places(tmp_path, ["b.heic"])
    holder = places.holder(B, PurePath("others/\u00e9.png"))
    assert holder is not None
    assert holder.stays


@pytest.mark.parametrize("name", ["2026", "2026/12"])
def test_a_file_where_a_folder_goes_blocks_it(tmp_path: Path, name: str) -> None:
    """The part that is in the way is named, and a link to nothing is in the way too."""
    folder = PurePath("2026/12")
    put(tmp_path, name, "a file")
    assert Places(tmp_path, []).blocker(folder) == PurePath(name)
    (tmp_path / name).unlink()
    assert Places(tmp_path, []).blocker(folder) is None
    (tmp_path / name).symlink_to("gone")
    assert Places(tmp_path, []).blocker(folder) == PurePath(name)


def test_a_file_that_leaves_blocks_no_folder(tmp_path: Path) -> None:
    """Its step runs before the one that makes the folder."""
    put(tmp_path, "2026", "a file")
    places = Places(tmp_path, ["2026"])
    assert places.blocker(PurePath("2026/12")) == PurePath("2026")
    places.leave(PurePath("2026"))
    assert places.blocker(PurePath("2026/12")) is None


def test_a_file_the_run_puts_where_a_folder_goes_blocks_it(tmp_path: Path) -> None:
    """The file is not on disk under that name yet, and it is by the time the folder is made."""
    put(tmp_path, "2026", "a file")
    places = Places(tmp_path, ["2026", "b.heic"])
    places.take(PurePath("2026"), PurePath("others/2026"))
    assert places.blocker(PurePath("others/2026/12")) == PurePath("others/2026")
    assert places.blocker(PurePath("others/2027/12")) is None


def test_the_copy_numbers_in_use_are_those_on_disk_and_in_the_plan(tmp_path: Path) -> None:
    """Only those of the same name and extension count, in any case."""
    for name in ["a-002.heic", "a-010.HEIC", "a-003.jpg", "b-004.heic", "a-05.heic", "-001.heic"]:
        put(tmp_path, f"2026/{name}", name)
    put(tmp_path, "2026/.-001", "a hidden file whose name is all dots before the number")
    places = Places(tmp_path, ["b.heic"])
    places.take(B, PurePath("2026/a-006.heic"))
    assert places.later_numbers(PurePath("2026/a.heic"), 0) == [2, 6, 10]
    assert places.later_numbers(PurePath("2026/a.heic"), 6) == [10]
    assert places.later_numbers(PurePath("others/a.heic"), 0) == []


def test_the_namesakes_of_a_place_differ_in_the_tag_and_the_extension(tmp_path: Path) -> None:
    """On disk or in the plan, and in any case, but not under another copy number."""
    name = "20261213_121249"
    for each in [f"{name}.HEIC", f"{name}_E.heic", f"{name}-001.xmp", f"{name}.heic.xmp", "b.xmp"]:
        put(tmp_path, f"2026/{each}", each)
    places = Places(tmp_path, ["b.dng"])
    places.take(PurePath("b.dng"), PurePath(f"2026/{name}.dng"))
    found = [each.name for each in places.namesakes(PurePath(f"2026/{name}.jpg"))]
    assert sorted(found) == [f"{name}.HEIC", f"{name}.dng", f"{name}_E.heic"]
    assert places.namesakes(PurePath(f"others/{name}.jpg")) == []
