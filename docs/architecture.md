# How tidymedia works

This page explains how a run decides where each file goes. Read it before you change a rule. The
[README](../README.md) says what goes where. This page says how and why.

## A run in five steps

A run reads all it needs first, plans every step in memory, and only then touches the disk. So a dry
run prints exactly what a real run does, and a planner bug can stop a run but cannot lose a file.

1. Read (`exiftool.py`). One exiftool call reads the tags of every photo and video directly in the
   folder. `SORTED` in `followers.py` lists the extensions that a run takes, and it never touches
   another file: a PDF carries a date too. A sidecar, or a file that exiftool cannot read, gets a
   `Media` with no tags, so it can follow a photo.
2. Group (`followers.py`). Each file either leads a group or follows the photo of one: a Live Photo
   video, an edit, an `.AAE`, or a clip's `.CPF`, `.SRT` or `.LRF`. A follower moves with its photo
   and takes the photo's new name.
3. Sort by kind (`triage.py`). If a group's photo comes from an Apple camera, the folder is an
   iPhone import, and each group gets a kind: camera, screenshot, app copy, or other. A folder
   without an Apple file has no kinds.
4. Plan (`plan.py`). The planner gives each group a place and lists the steps: `Move`, `Drop`
   (delete a copy) and `Keep` (leave a file where it is, and say why). It asks `places.py` which
   file holds a name.
5. Carry out (`apply.py`). The steps run in the planned order. A step that finds its target taken
   stops the run instead of overwriting the file there.

`main.py` joins the steps and turns errors into exit codes. `naming.py` gives the name and the
folder a file wants, and reads such a name back on a later run. `models.py` holds the values that
pass between the steps.

## Grouping: a link needs evidence

A wrong link renames a file to another photo's name, and the result looks correct. So a file needs
evidence in its tags or in its name before it follows a photo. Only a photo or a video can lead: an
`.XMP` with the same number is no photo to follow.

| Follower                         | Evidence                                                     |
| -------------------------------- | ------------------------------------------------------------ |
| `IMG_1234.MOV`                   | It carries the still's Apple `ContentIdentifier`.            |
| `IMG_1234.JPG`, beside a RAW     | The RAW of its name has the same camera, date and subsecond. |
| `IMG_E1234.HEIC`, an edit        | A photo of its number has the same kind, or no kind at all.  |
| `IMG_1234.AAE`, the edits        | The photos of its number that were edited are of one kind.   |
| `IMG_1234.AAE` with no edit      | The photos of its number are all of one kind.                |
| `IMG_O1234.AAE`, the adjustments | A photo of its number that says it is the camera's.          |
| `IMG_1234.xmp`                   | The photos of the same whole name are all in one group.      |
| `IMG_1234.CR3.xmp`               | A photo or a video has that whole file name.                 |
| `.CPF`, `.SRT`, `.LRF`           | An `.MP4` of the same whole name, or else a `.MOV`.          |

Without evidence the file stands alone and sorts by its own tags. Two photos can share a number
after the iPhone's counter wraps, for example a screenshot and a camera photo. That is why a
fallback that "probably finds the photo" is not allowed. For the same reason the edit of a photo
never follows a video, and the edit of a video never follows a photo. Nor does an edit follow a file
that carries another Apple `ContentIdentifier`.

A second run must find the same links, so the renamed forms count too: `X_E.heic` is the edit of
`X.heic`, and `X_O.aae` holds its adjustments. A tag at the end of a name counts only when the rest
is a name that a run gives: a date, or a name with its size added, with a copy number or none. So
`trip_E.jpg` is a photo of its own. `_O` counts only on an `.AAE`, the one file the camera writes it
on, and `_E` never does: the edits to a photo are in the `.AAE` of the photo's own name.

An edit whose photo is gone is sorted as a photo of its own. Without a date it is renamed for its
size, as `IMG_E1234-4032x3024.heic`, and its `.AAE` takes the edit's whole name. A second run finds
the `.AAE` by that name. If the still of a Live Photo is gone and its edited still is there, the
video follows the edited still, by the same `ContentIdentifier`.

A JPEG and its RAW make one group, because each on its own takes the first name that is free for its
extension. The JPEG of one shot could then land under the name of another shot's RAW. The JPEG
stands alone if either file has no date, or if the two carry different Apple identifiers.

A sidecar can carry the date of its photo or clip: an `.XMP` does, and an `.LRF` is a small video.
On its own tags it would be named like a photo, and could land beside another photo of the same
second. So `exiftool.py` does not read the tags of any sidecar.

An `.XMP` is linked last, when every photo has its group, because it goes where its photo goes: the
`.XMP` of an edit is `X_E.xmp`, and it stays with an edit that stands alone. A plain `IMG_1234.xmp`
belongs to the photo before a video of that name, because programs put the extension in the name
when they write one for a video.

Two photos from one second can share a stem when their extensions differ, such as `X.heic` and
`X.dng`. A run gives them one only when neither has an edit or a sidecar, but another program, or a
sidecar added later, can leave such a folder. An edit takes a still with its own extension first, so
`X_E.heic` stays with `X.heic`. The camera's adjustments go first to a photo that was edited, so
`X_O.aae` stays with `X.heic` too. A plain `X.aae` with no edit beside two such photos still goes
with the first by name.

If two followers of one photo want the same name beside it, nothing tells which one belongs there.
The first in name order follows, and the second stands alone.

## Kinds: the tags decide

In an iPhone import a file's own tags give its kind. A file whose tags do not say goes to `others/`,
even when a camera photo or a screenshot shares its number. If it went with that photo, the second
run would sort it again: by then the photo is in its date folder, or has another name.

One case is safe. If every file of its number that has a kind is an app's copy, the file is one too.
The video of an Insta360 Live Photo carries no tags, and its still does. The two keep their names
and leave the folder in one run, so a second run does not see one without the other. (If one of the
names is taken in `camera-copies/`, that file stays, and the next run sorts it as one of the
others.)

## Names: a second run reads them back

An undated file gets its image size after its name, and a copy number after that. A second run must
not add them again. So the size comes off first, but only the file's own size, with a copy number
behind it or none. Any other number at the end is part of the name: `page-002.png` stays page 2 as
`page-002-2480x3508.png`, and `banner-16x9.png` becomes `banner-16x9-1920x1080.png`.

## Planning

### The order

Groups are planned in date order, and then by subsecond, so of two photos from one second the
earlier one keeps the plain name. Of two copies of one moment, the one that already has its name
goes first and keeps it. Files without a date come last.

### Waiting for a name

A file on disk holds its name until the run plans it. If a group wants a name that a file of this
run holds, the group waits until that file is planned. If the file moves away or is deleted, the
name is free, because the steps run in order and the file is gone before the next one arrives.

When every group left is waiting, some of them hold a name another wants. To free a name first, the
planner must use a temporary name. Instead it places the first of them as it stands, which can give
it a copy number. That frees its name, and the others go on from there. A second run tidies the
number away.

### Copy numbers

A renamed group takes the first copy number that is free for the photo and for each follower, so
`20261213_121249-001.heic` and `20261213_121249-001.mov` are always one Live Photo. A follower never
lands beside another photo.

Two groups can share a number when their extensions differ, but not when one of them has an edit or
a sidecar. A second run could not tell whether `X.aae` belongs to `X.heic` or to `X.jpg`, and
Lightroom would read `X.xmp` for either. So the group that comes later takes the next number,
whichever of the two has the edit or the sidecar. Photos that already share such a name keep it.

With `--keep-names` there is no number to add. A group moves only when every one of its names is
free in the target folder, or when it is a copy of the group there. Otherwise it stays where it is
as one.

### Copies

All of these must hold before a photo is deleted as a copy:

- A file at its target name, or at one of the copy numbers after it, holds the same image. The image
  data hash decides, so a copy with other tags is still a copy. The hash leaves out the video in a
  motion photo, so the size of what is attached must be equal too. A file without image data, such
  as an `.AAE`, must match byte for byte.
- That file stays: it is planned to stay, or it is on disk and this run does not touch it. A link
  breaks when its target goes, so a link or a folder never stays. Without this rule, two copies that
  each hold the name the other wants both go.
- Each follower can join the copy: its name beside the copy is free, or holds the same content.
  Otherwise the follower stays behind under the photo's old name when the photo goes, and the next
  photo to take that name adopts it.

If any of these fails, the photo is no copy, and the group moves on to the next copy number.

### Case

macOS compares names without case, and Linux minds case. `places.py` handles the two, so the planner
does not need to know which disk it is on:

- A name on disk means the file that the disk itself finds under it. macOS finds `a.HEIC` under
  `a.heic`. Linux does not, and can hold both.
- A planned name is compared without case, which is safe on both. On Linux this can treat two names
  as one. Then a photo takes a copy number it did not need, or with `--keep-names` stays until the
  next run.
- A file that leaves frees only its own name, compared exactly. On Linux another file can hold the
  same name in another case and stay.

`apply.py` checks each target once more before a move. If the target exists and differs from the
source only in case, it lists the folder to tell whether the two names are one file.

### A file where a folder goes

A file named `2026` or `others` in the folder being sorted blocks the folder of that name. A group
whose target folder has a file or a broken link in its path stays where it is, and its line says
which name is not a folder. A link to a folder counts as a folder. A name without an extension is no
photo, so the run does not move that file away.

The planner itself does not rely on that. If a file it sorts holds the name of a folder, the group
waits until the file is planned to leave. A folder that a planned move makes holds its name too.

### Speed

`places.py` reads each folder once, because planning changes no folder. It checks a name in another
case against that listing, and it keeps an index of the copy numbers in use for each name. So a full
month folder plans as fast as an empty one, and so does a folder whose names differ from the ones
the run gives only in case.

## Carrying out

A move is a rename. If the date folder is a link to another disk, a rename cannot reach it, so the
file is copied there and then deleted.

## What a second run can still change

A second run over a sorted folder changes nothing. In these cases the next run can still move or
delete a file. Most start with names that do not fit the files' own dates:

- Two files that each hold the name the other wants leave a copy number behind, as described above.
- An `.AAE` that stood alone keeps its name. If a photo leaves that name, or takes it, the next run
  can find one clear photo for the `.AAE` where the first run found two or none.
- A photo is imported again with a new edit or sidecar, and another photo or video has the name of
  the copy in the date folder. The run reads no tags there, so it cannot tell whether that file is
  of the same shot, and it keeps the photo under a copy number. A run over the date folder reads the
  tags, and can delete the copy then.
- A file that stayed where it was, because its place was taken, is sorted again. If every Apple file
  has left the folder by then, it is no longer an iPhone import, and the file goes to its date
  folder.

## The layering

Each module imports only the modules below it, and only `exiftool.py` runs a process. The rules in
`followers.py`, `triage.py` and `naming.py` touch no file, so a test can hand them any folder
without a disk or exiftool. `[tool.importlinter]` in `pyproject.toml` checks this on every commit,
and ruff bans `pathlib.Path` outside the modules that do I/O.

```text
main
apply | exiftool | plan
followers | places
triage | naming
models | errors
```
