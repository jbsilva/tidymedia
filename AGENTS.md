# AGENTS.md

Guidance for AI tools, such as Claude Code, that work in this repository.

## What this is

`tidymedia` names each photo and video for its date, files it under `YYYY/MM`, and moves the files
that belong to it along with it. The README says what goes where. Read it before you change a rule.

A run reads every tag with one exiftool call, plans every move in memory, and only then touches the
disk. Each module owns one slice:

- `exiftool.py` - the only module that runs a process. It reads the tags with one call, and hashes
  image data with one more exiftool that stays open for the run.
- `followers.py` - which file belongs to which photo: Live Photo videos, a RAW's JPEG, edits,
  `.AAE`, `.XMP`, and a clip's `.CPF`, `.SRT` and `.LRF`. **A wrong link here renames a file to
  another photo's name**, and the result looks correct.
- `triage.py` - the kind of each file in an iPhone import, and whether a folder is one.
- `naming.py` - the name and the folder a file gets, and how to read such a name back.
- `places.py` - which file holds each name, on disk and in the plan so far. All that differs between
  a disk that ignores case and one that minds it is here and in `apply.py`.
- `plan.py` - where each group goes, its copy number, and whether it is a copy.
- `apply.py` - carries out the actions.
- `models.py` - the values that pass between the modules.
- `main.py` - the cyclopts command. It stays thin and turns errors into exit codes.

`[tool.importlinter]` in pyproject.toml checks this layering on every commit: a module imports only
the layers below it, only `exiftool.py` runs a process, and the rules in `followers.py`, `triage.py`
and `naming.py` touch no file. ruff adds the half that import-linter cannot see: those modules
import `PurePath` from pathlib, so `pathlib.Path` is banned outside the modules that do I/O. A new
module joins a layer and the lists in the contracts, or they stop covering it.

## Rules that are easy to break

- **Link a follower only on evidence.** A Live Photo video needs the still's `ContentIdentifier`. An
  edit goes only with a photo of its own kind, or with one whose kind is unknown. An `.AAE` follows
  its edit, and `IMG_O` adjustments follow the camera's photo. If the evidence is missing, the file
  stands alone and sorts by its own tags. A fallback that "probably finds the photo" pairs a
  screenshot's edits with a camera photo that shares its number, which happens in real imports.
- **The plan's order is the order on disk.** A file holds its name until the run plans it. A later
  step can take the name only after an earlier step moved or deleted the file. `apply.py` runs the
  steps in that order and never overwrites, so a planner bug stops the run instead of losing a file.
- **A copy is deleted only for a file that stays**: one planned to stay, or one on disk that the run
  does not touch, and never a link or a folder. Two copies that each name the other would otherwise
  both go.
- **A group moves as one.** A renamed photo takes the first copy number free for it and for every
  follower, so a follower never lands beside another photo. A photo with an edit or a sidecar shares
  its name with no other photo, even when the extensions differ.
- **A second run changes nothing.** Every naming rule must give a file that is already sorted its
  current name, and every rule for a kind or a follower must read the names a run gives. The
  property tests guard this. `docs/architecture.md` lists the few exceptions, most for files whose
  names do not fit their own dates.
- A camera card has no Apple file, so it is never an iPhone import, and its Canon files never go to
  `camera-copies/`.

## Code style

- Python 3.15 syntax: `match`, `type` aliases, PEP 758 `except A, B:`. An import used only in
  annotations is a PEP 810 `lazy` import.
- 100 columns for code, comments and docstrings. Write comments in plain language, and explain the
  why. A comment states the rule, never a count or a version that a later change makes false.
- Join clauses with a colon, with parentheses, or as two sentences. Dashes stay out of prose.

## Tests

- `tests/helpers.py` builds `Media`, and writes, plans and reads back a folder. The tests write
  files into `tmp_path` and stand in for exiftool. Only `test_end_to_end.py` runs exiftool, on PNGs
  it makes, and it skips where exiftool is missing.
- The planner has three test modules: `test_places.py` for who holds a name, `test_plan.py` for the
  place each file gets, and `test_copies.py` for what is deleted as a copy.
- `test_properties.py` checks three rules on folders Hypothesis makes up: no image is lost, a group
  moves as one, and a second run changes nothing. After a change to the planner, search longer, and
  on a disk that minds case too, because macOS ignores case and Linux does not:
  `HYPOTHESIS_PROFILE=thorough uv run pytest tests/test_properties.py --basetemp=<folder>`.
- Add a test with every change of behavior. Coverage stays near 100%.

## Before committing

```bash
uv run poe check   # ruff lint and format, ty, import-linter, then every prek hook
uv run poe test    # the test suite
```

## Git

- Make small, atomic commits: one logical change each, with an imperative subject and a body that
  says why. Commit each change once its checks pass.
- If the user asks for a push in this turn, push. Otherwise keep the commits local.
- Run every hook. If a hook fails, fix the cause.
- A `# noqa` or `# nosec` carries a one-line reason, as the existing ones do.
