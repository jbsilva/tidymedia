# tidymedia

[![MIT License](https://img.shields.io/badge/license-MIT-007EC7.svg?style=flat-square)](https://github.com/jbsilva/tidymedia/blob/main/LICENSE)
[![PyPI version](https://img.shields.io/pypi/v/tidymedia.svg?style=flat-square)](https://pypi.org/project/tidymedia/)
[![Python 3.15+](https://img.shields.io/badge/python-3.15+-blue.svg?style=flat-square)](https://www.python.org/downloads/)
[![tests](https://github.com/jbsilva/tidymedia/actions/workflows/tests.yml/badge.svg)](https://github.com/jbsilva/tidymedia/actions/workflows/tests.yml)
[![CodeQL](https://github.com/jbsilva/tidymedia/actions/workflows/codeql.yml/badge.svg)](https://github.com/jbsilva/tidymedia/actions/workflows/codeql.yml)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![prek](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/j178/prek/master/docs/assets/badge-v0.json)](https://github.com/j178/prek)

Organize photos and videos into date folders. Each file gets the name of the moment it was taken,
and the files that belong to a photo go with it: the video of a Live Photo, an edited copy, the
edits, and the sidecar files a camera writes beside a clip.

```console
$ tidymedia ~/Pictures/import
IMG_0045.HEIC -> 2026/12/20261212_104911.heic
IMG_0045.MOV -> 2026/12/20261212_104911.mov
IMG_0182.HEIC -> 2026/12/20261213_121249.heic
IMG_0182.AAE -> 2026/12/20261213_121249.aae
IMG_E0182.HEIC -> 2026/12/20261213_121249_E.heic
IMG_O0182.AAE -> 2026/12/20261213_121249_O.aae
IMG_0001.PNG -> screenshots/2026/12/20261211_122328.png
EBLB8799.JPG -> camera-copies/EBLB8799.JPG
8 moved, 0 removed, 0 left in place.
```

## Why this exists

A tool that renames each file by its own date splits the files that belong together:

- The video of a Live Photo is dated about three seconds after its still, so it gets another name.
- An edited photo has the same date as the original. It takes the plain name, and the original gets
  a copy number.
- An `.AAE` file has no date at all, so it stays behind.

Image Capture adds one more problem. It copies everything on an iPhone into one folder: photos from
the camera, screenshots, pictures saved from other apps, and the copies that the Canon and Insta360
apps put on the phone. tidymedia sorts each kind into its own folder.

## What goes where

Each file is named `YYYYMMDD_HHMMSS` and goes into the folder `YYYY/MM`. The date is
`DateTimeOriginal`. If a file has no `DateTimeOriginal`, the date is a video's `CreationDate`, which
an iPhone writes with its time zone, and then `CreateDate`. A video's `CreateDate` is read as UTC
and changed to local time, so a video and a photo of the same moment sort together. Two photos from
the same second get copy numbers, `-001`, `-002`, in the order they were taken. A photo and the
files that go with it take one copy number: the first one that is free for all of them.

These files go with a photo and take its new name:

| File                           | Is                                          | New name         |
| ------------------------------ | ------------------------------------------- | ---------------- |
| `IMG_1234.MOV`                 | the video of the Live Photo `IMG_1234.HEIC` | `X.mov`          |
| `IMG_E1234.HEIC`               | the edited photo                            | `X_E.heic`       |
| `IMG_1234.JPG`                 | the JPEG of the RAW photo `IMG_1234.CR3`    | `X.jpg`          |
| `IMG_1234.AAE`                 | the edits                                   | `X.aae`          |
| `IMG_O1234.AAE`                | the camera's own adjustments                | `X_O.aae`        |
| `IMG_1234.xmp`                 | the tags of the photo, from Lightroom       | `X.xmp`          |
| `IMG_1234.CR3.xmp`             | the tags of that one file, from darktable   | `X.cr3.xmp`      |
| `MVI_1234.CPF`                 | Canon's file beside a clip `MVI_1234.MP4`   | `X.cpf`          |
| `DJI_1234.SRT`, `DJI_1234.LRF` | DJI's files beside a clip `DJI_1234.MP4`    | `X.srt`, `X.lrf` |

The files beside a clip go with a `.MOV` clip in the same way.

If a `.MOV` and a still carry the same Apple `ContentIdentifier`, the `.MOV` goes with the still.
Otherwise it is sorted by its own date. A JPEG or a HEIC goes with a RAW photo of its name if both
come from the same camera and the same moment.

An `.xmp` file goes with the photo in its name, or with a video if no photo has the name. Two photos
from one second can share a name when their extensions differ, but a photo with an edit or a sidecar
file, such as `X_E.heic`, `X.aae` or `X.xmp`, shares its name with no other photo.

If the photo or the clip of an `.xmp`, `.AAE`, `.CPF`, `.SRT` or `.LRF` file is not there, the file
keeps its name. In an iPhone import it goes to `others/`.

A file with no date keeps its name, and its image size is added: `saved-1500x1500.png`. A file with
no date and no size stays as it is.

### An iPhone import

If a folder holds a photo or a video from an Apple camera, tidymedia treats it as an iPhone import.
In that folder:

| Kind                                  | Found by                                         | Goes to                                      |
| ------------------------------------- | ------------------------------------------------ | -------------------------------------------- |
| Camera photos and videos              | `Make` is `Apple`                                | `YYYY/MM/`                                   |
| Screenshots                           | `UserComment` is `Screenshot`                    | `screenshots/YYYY/MM/`                       |
| Copies from the Canon or Insta360 app | the camera's `Make`, or `Software` says Insta360 | `camera-copies/`, names kept                 |
| Other photos and videos               | none of the above                                | `others/YYYY/MM/`, or `others/` with no date |

A folder without an Apple file, such as a camera card, is sorted as one lot. Its Canon files go to
the date folders, not to `camera-copies/`.

### Copies

If a file with the same image is already at the target name, or at one of its copy numbers, the new
file is deleted. The image data decides, not the whole file, because Lightroom and image taggers
often write tags into the copy that was there first. A photo that carries a video, such as an
Android motion photo, is a copy only of a file that carries a video of the same size. A file without
image data, such as an `.AAE`, must match byte for byte.

A photo is a copy only if each file that goes with it can join the copy too: its name beside the
copy is free, or it holds the same content. Otherwise the photo and its files take the next copy
number together. With `--keep-names` they all stay where they are. A photo whose edits differ from
the edits beside the copy is a different version, so tidymedia keeps it.

A file is deleted only as a copy of a file that stays: a file in a date folder, or a file that this
run leaves where it is. Of two copies in the folder, the one that already has its name stays. A link
or a folder is never the file that stays. A link breaks when its target goes.

A file that is already on disk keeps its name. tidymedia never overwrites a file.

## Requirements

- Python 3.15 or later.
- [exiftool](https://exiftool.org) on `PATH`. On macOS, `brew install exiftool` installs it.

## Installation

tidymedia is on [PyPI](https://pypi.org/project/tidymedia/). Install it with
[uv](https://docs.astral.sh/uv/), which also downloads Python 3.15 if you do not have it:

```sh
uv tool install tidymedia
```

To try it without installing it, print the plan for a folder. This changes nothing:

```sh
uvx tidymedia --dry-run ~/Pictures/import
```

## Usage

```sh
tidymedia [DIRECTORY] [--keep-names] [--in-place] [--dry-run] [--delete-lrf]
```

`DIRECTORY` is the current folder by default. Only the photos, the videos and their sidecar files
directly in it move. Any other file, such as a PDF, stays as it is, and so do hidden files, links
and folders.

| Option            | Effect                                                                      |
| ----------------- | --------------------------------------------------------------------------- |
| `--keep-names`    | Move each file into its date folder, and keep its name.                     |
| `--in-place`      | Rename each file for its date, and keep it in the folder.¹                  |
| `-n`, `--dry-run` | Print the plan, and change nothing.                                         |
| `--delete-lrf`    | Delete the low-resolution `.LRF` copy a DJI camera writes beside each clip. |

¹ In an iPhone import, only the camera's photos stay in the folder. The other kinds still go to
their own folders.

The run prints one line after each file it moves or removes, so a run that stops on an error lists
only what it did. A file that cannot move is reported on standard error and stays where it is. This
happens when its target holds a different file, or when a file that stays has the name of the folder
it goes to, such as `2026`. The files that go with it stay too, and each has a line of its own.

## Limits

- A video without a `CreationDate`, such as one from most cameras, gets the time of the computer's
  time zone. If you took it in another zone, its name is off by the difference.
- If a Live Photo's video and its still differ in name or in `ContentIdentifier`, the video is
  sorted by its own date. This also applies to a video whose still was deleted, unless the edited
  still is there.
- An edit whose photo is not in the folder is sorted by its own tags, as a photo. An `.AAE` without
  its photo goes with the edit of its number. Without an edit, the `.AAE` stays where it is, or goes
  to `others/` in an iPhone import.
- An `.AAE` stays alone in the same way when a camera photo and another picture, such as a
  screenshot, share its number, unless only one of the two has an edit. The same applies to two
  pictures with no tags. Nothing else tells which of the two was edited.
- With `--keep-names`, a file whose name is already taken in the date folder stays where it is.
  There is no copy number to add. The files that go with it stay too.

## Development

```sh
uv run poe check   # ruff lint and format, ty, import-linter, then every prek hook
uv run poe test    # the test suite
```

[How tidymedia works](https://github.com/jbsilva/tidymedia/blob/main/docs/architecture.md) explains
how a run plans each move, and
[Development](https://github.com/jbsilva/tidymedia/blob/main/docs/development.md) explains the
tests, including the property tests and mutation testing.

The end-to-end tests need exiftool. They are skipped where it is not installed. If
`TIDYMEDIA_REQUIRE_EXIFTOOL=1` is set, a missing exiftool fails them instead. To run only these
tests, use `uv run pytest -m integration`.

CI runs the suite on Linux and macOS with `TIDYMEDIA_REQUIRE_EXIFTOOL=1`. The runners have no
exiftool, so `scripts/install_exiftool.py` downloads one pinned release and checks its SHA-256.

## License

[MIT](https://github.com/jbsilva/tidymedia/blob/main/LICENSE)
