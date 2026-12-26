"""Reading exiftool's JSON, and calling exiftool, which the other tests never do."""

import io
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from tidymedia import exiftool
from tidymedia.errors import ExiftoolError
from tidymedia.exiftool import parse
from tidymedia.models import Media


def entry(name: str, **tags: object) -> dict[str, object]:
    """One file as exiftool prints it, with ./ in front of the name as the argument file has it."""
    return {"SourceFile": f"./{name}", **tags}


def test_parse_reads_the_tags_that_sort_a_file() -> None:
    """Each tag lands in its field, and the date prefers DateTimeOriginal."""
    text = json.dumps(
        [
            entry(
                "IMG_0045.HEIC",
                Make="Apple",
                Software="27.2.1",
                ContentIdentifier="7D35",
                DateTimeOriginal="2026-12-12T10:49:11",
                CreateDate="2026-12-12T10:49:12",
                SubSecTimeOriginal=171,
                ImageSize="4032x3024",
            )
        ]
    )
    assert parse(text) == {
        "IMG_0045.HEIC": Media(
            name="IMG_0045.HEIC",
            make="Apple",
            software="27.2.1",
            content_id="7D35",
            taken=datetime(2026, 12, 12, 10, 49, 11),
            subsec="171",
            size="4032x3024",
        )
    }


def test_parse_falls_back_to_create_date() -> None:
    """A video has no DateTimeOriginal."""
    media = parse(json.dumps([entry("IMG_0045.MOV", CreateDate="2026-12-12T10:49:14")]))
    assert media["IMG_0045.MOV"].taken == datetime(2026, 12, 12, 10, 49, 14)


def test_parse_dates_a_video_by_the_clock_where_it_was_taken() -> None:
    """An iPhone in Brazil writes 18:30 with its zone, and the computer in Germany says 23:30."""
    text = json.dumps(
        [entry("a.MOV", CreationDate="2026-07-10T18:30:00", CreateDate="2026-07-10T23:30:00")]
    )
    assert parse(text)["a.MOV"].taken == datetime(2026, 7, 10, 18, 30)


def test_parse_reads_a_number_tag_as_text() -> None:
    """Exiftool prints Software 27.3 as a JSON number."""
    assert parse(json.dumps([entry("a.JPG", Software=27.3)]))["a.JPG"].software == "27.3"


@pytest.mark.parametrize("value", ["0000:00:00 00:00:00", "", "garbage"])
def test_parse_drops_a_date_it_cannot_read(value: str) -> None:
    """An unformatted date means exiftool could not read it, so the file has no date."""
    assert parse(json.dumps([entry("a.JPG", DateTimeOriginal=value)]))["a.JPG"].taken is None


def test_parse_drops_an_image_size_that_is_not_width_by_height() -> None:
    """The size becomes part of a file name, so only digits and an x are let through."""
    assert parse(json.dumps([entry("a.JPG", ImageSize="0x0/../x")]))["a.JPG"].size is None


def test_parse_reads_empty_output_as_no_files() -> None:
    """Exiftool prints nothing at all when every file failed."""
    assert parse("") == {}


def test_parse_reports_output_that_is_not_json() -> None:
    """A wrapper around exiftool can print a warning first, and the run says so without a trace."""
    with pytest.raises(ExiftoolError, match="not JSON: 'Warning"):
        parse("Warning: something\n[]")


@pytest.mark.parametrize("text", ["null", "{}", '[{"SourceFile": "./a.JPG"}, 1]'])
def test_parse_reports_json_that_is_not_a_list_of_files(text: str) -> None:
    """Only a list of objects describes files."""
    with pytest.raises(ExiftoolError, match="not a list of files"):
        parse(text)


def completed(stdout: str = "", returncode: int = 0, stderr: str = "") -> object:
    """Build what subprocess.run hands back."""
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def test_read_gives_every_name_a_media_even_without_tags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A .CPF is not read, yet it must still follow its clip."""
    arg_files: list[str] = []

    def run(argv: list[str], **kwargs: object) -> object:
        arg_files.append(str(kwargs["input"]))
        return completed(json.dumps([entry("C0001.MP4", CreateDate="2026-12-12T10:49:14")]))

    monkeypatch.setattr(subprocess, "run", run)
    media = exiftool.read(tmp_path, ["C0001.MP4", "C0001.CPF", "-odd.jpg"])
    assert media["C0001.CPF"] == Media("C0001.CPF")
    assert media["C0001.MP4"].taken is not None
    assert arg_files == ["./C0001.MP4\n./-odd.jpg"]


def test_read_takes_video_times_as_utc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A QuickTime video stores its times in UTC, and exiftool turns them to local time when asked.

    No test can make a video, so this one looks at the options instead.
    """
    calls: list[list[str]] = []

    def run(argv: list[str], **_: object) -> object:
        calls.append(argv)
        return completed("[]")

    monkeypatch.setattr(subprocess, "run", run)
    exiftool.read(tmp_path, ["IMG_0045.MOV"])
    [argv] = calls
    assert argv[argv.index("-api") + 1] == "QuickTimeUTC"


@pytest.mark.parametrize("name", ["IMG_0002.XMP", "DJI_0002.LRF", "DJI_0002.SRT", "IMG_0002.AAE"])
def test_read_leaves_the_tags_of_a_sidecar_to_its_photo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """It carries the date of its photo or clip, and on that date it could land beside another."""

    def run(*_: object, **__: object) -> object:
        raise AssertionError

    monkeypatch.setattr(subprocess, "run", run)
    assert exiftool.read(tmp_path, [name]) == {name: Media(name)}


def test_read_runs_nothing_for_no_files(tmp_path: Path) -> None:
    """An empty folder needs no exiftool."""
    assert exiftool.read(tmp_path, []) == {}


# On Linux a name can hold a byte that is not UTF-8, which Python reads as a lone surrogate.
NOT_UTF8 = b"a\xff.jpg".decode(errors="surrogateescape")


@pytest.mark.parametrize("odd", ["a\nb.jpg", "a\rb.jpg", NOT_UTF8])
def test_read_never_lists_a_name_that_exiftool_would_misread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, odd: str
) -> None:
    """Past the break exiftool would read options, so the name gets no tags and no exiftool run."""

    def run(*_: object, **__: object) -> object:
        raise AssertionError

    monkeypatch.setattr(subprocess, "run", run)
    assert exiftool.read(tmp_path, [odd]) == {odd: Media(odd)}


def test_read_reports_a_missing_exiftool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The error names the program, not a bare FileNotFoundError."""

    def run(argv: list[str], **kwargs: object) -> object:
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(ExiftoolError, match="not installed"):
        exiftool.read(tmp_path, ["a.JPG"])


def test_read_raises_when_exiftool_fails_and_prints_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no output there is nothing to sort by."""
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: completed("", 2, "Error: bad"))
    with pytest.raises(ExiftoolError, match="Error: bad"):
        exiftool.read(tmp_path, ["a.JPG"])


def test_read_keeps_the_files_exiftool_read_when_one_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exit code 1 with output means one file of many failed."""
    text = json.dumps([entry("a.JPG", Make="Apple")])
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: completed(text, 1, "Error: b.JPG"))
    assert exiftool.read(tmp_path, ["a.JPG", "b.JPG"])["a.JPG"].make == "Apple"


class FakeExiftool:
    """Stand in for an exiftool that stays open: it answers each request with the next reply."""

    def __init__(self, *replies: str) -> None:
        """Queue one reply for each request, as exiftool prints it."""
        self.stdin = io.StringIO()
        self.stdout = io.StringIO("".join(f"{reply}\n{{ready}}\n" for reply in replies))
        self.closed = False

    def wait(self) -> int:
        """Finish, and note that the hasher asked exiftool to stop first."""
        self.closed = self.stdin.closed
        return 0


def hashes(**by_name: str | None) -> list[str]:
    """Build exiftool's reply for each file, with its hash or with no image data."""
    return [
        json.dumps([entry(name) | ({"ImageDataHash": value} if value else {})])
        for name, value in by_name.items()
    ]


def test_a_hasher_starts_one_exiftool_and_asks_each_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two copies with different metadata hold the same image, and a repeated question is free."""
    started: list[FakeExiftool] = []

    def popen(argv: list[str], **_: object) -> FakeExiftool:
        started.append(FakeExiftool(*hashes(a="fea8", b="fea8")))
        return started[-1]

    monkeypatch.setattr(subprocess, "Popen", popen)
    with exiftool.Hasher() as hasher:
        assert hasher.same(tmp_path / "a.JPG", tmp_path / "b.JPG")
        assert hasher.image_hash(tmp_path / "a.JPG") == "fea8"
        assert started[0].stdin.getvalue().count("-execute") == 2
    assert len(started) == 1
    assert started[0].closed


def test_a_hasher_compares_bytes_without_image_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An .AAE has no image data, so only identical bytes make two of them the same."""
    for name, text in [("a.AAE", "edits"), ("b.AAE", "edits"), ("c.AAE", "other edits")]:
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(
        subprocess, "Popen", lambda *_, **__: FakeExiftool(*hashes(a=None, b=None, c=None))
    )
    with exiftool.Hasher() as hasher:
        assert hasher.same(tmp_path / "a.AAE", tmp_path / "b.AAE")
        assert not hasher.same(tmp_path / "a.AAE", tmp_path / "c.AAE")


def test_a_hasher_never_sends_a_name_that_exiftool_would_misread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past the break exiftool would read options, so the file counts as one with no image data."""

    def popen(*_: object, **__: object) -> object:
        raise AssertionError

    monkeypatch.setattr(subprocess, "Popen", popen)
    folder = tmp_path / "a\n-q"
    folder.mkdir()
    monkeypatch.chdir(folder)
    with exiftool.Hasher() as hasher:
        assert hasher.image_hash(tmp_path / "a\n-b.jpg") is None
        assert hasher.image_hash(Path("c.jpg")) is None
        # A name that is not UTF-8 cannot be written to exiftool at all.
        assert hasher.image_hash(tmp_path / NOT_UTF8) is None


def test_a_hasher_reports_a_missing_exiftool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error names the program, not a bare FileNotFoundError."""

    def popen(argv: list[str], **_: object) -> object:
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr(subprocess, "Popen", popen)
    with exiftool.Hasher() as hasher, pytest.raises(ExiftoolError, match="not installed"):
        hasher.image_hash(tmp_path / "a.JPG")


def test_a_hasher_reports_an_exiftool_that_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no answer there is nothing to compare by."""
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool())
    with exiftool.Hasher() as hasher, pytest.raises(ExiftoolError, match="stopped"):
        hasher.image_hash(tmp_path / "a.JPG")


def test_a_hasher_trusts_two_hashes_without_reading_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two videos can be large, and different hashes already say they differ."""
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool(*hashes(a="1", b="2")))
    with exiftool.Hasher() as hasher:
        assert not hasher.same(tmp_path / "missing-a.MOV", tmp_path / "missing-b.MOV")


def test_a_hasher_reads_every_byte_of_two_files_of_one_size_and_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A copy tool keeps the time, so size and time alike say nothing about the content."""
    for name, text in [("a.AAE", "edits"), ("b.AAE", "other")]:
        (tmp_path / name).write_text(text)
        os.utime(tmp_path / name, (1_000_000_000, 1_000_000_000))
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool(*hashes(a=None, b=None)))
    with exiftool.Hasher() as hasher:
        assert not hasher.same(tmp_path / "a.AAE", tmp_path / "b.AAE")


def test_a_hasher_gives_no_hash_when_exiftool_answers_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exiftool prints nothing for a file it cannot read at all."""
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool(""))
    with exiftool.Hasher() as hasher:
        assert hasher.image_hash(tmp_path / "gone.JPG") is None


def test_a_hasher_compares_bytes_when_one_file_has_no_image_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With one hash only, the bytes decide."""
    for name in ["a.JPG", "b.AAE"]:
        (tmp_path / name).write_text("same bytes")
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool(*hashes(a="1", b=None)))
    with exiftool.Hasher() as hasher:
        assert hasher.same(tmp_path / "a.JPG", tmp_path / "b.AAE")


def test_a_hasher_reports_an_answer_that_is_not_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer to one file is read the same way as the tags."""
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: FakeExiftool("Warning: something"))
    with exiftool.Hasher() as hasher, pytest.raises(ExiftoolError, match="not JSON"):
        hasher.image_hash(tmp_path / "a.JPG")
