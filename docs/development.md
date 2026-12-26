# Development

This page explains how to set up the project, run the checks, and test a change. Read
[How tidymedia works](architecture.md) before you change a rule, and `AGENTS.md` for the rules that
are easy to break.

## Set up

You need [uv](https://docs.astral.sh/uv/) and [exiftool](https://exiftool.org). uv installs the
Python version that `.python-version` names, and every tool the checks use.

```sh
uv sync
uvx prek install
```

The second command installs the git hooks. They run on each commit and check the commit message too.

## The checks

```sh
uv run poe check   # ruff lint and format, ty, import-linter, then every prek hook
uv run poe test    # the test suite, with branch coverage
```

`uv run poe` lists every task. CI runs the tests on Linux and macOS, and it runs ruff, ty,
import-linter, bandit and zizmor. The other hooks run only on your machine: the spelling checks, the
Markdown and docstring formatters, pyupgrade, and the Renovate validator. So install the hooks.

## The tests

The tests write files into `tmp_path` and stand in for exiftool, so most of them need neither a real
photo nor exiftool. `tests/helpers.py` builds the `Media` a test hands to the rules, and writes,
plans and reads back a folder. The planner has three test modules: `test_places.py` for who holds a
name, `test_plan.py` for the place each file gets, and `test_copies.py` for what is deleted as a
copy.

| Kind       | Where                | What it checks                                        |
| ---------- | -------------------- | ----------------------------------------------------- |
| Unit       | `test_<module>.py`   | One rule, with the tags and the files the test gives. |
| Properties | `test_properties.py` | Rules that hold for any folder Hypothesis makes up.   |
| End to end | `test_end_to_end.py` | The whole command, with the real exiftool, on PNGs.   |
| Mutation   | `uv run poe mutate`  | Whether the tests catch a small change to the code.   |

Add a test with every change of behavior. Coverage stays near 100%.

### Property tests

`test_properties.py` writes up to eight photos into a folder, sorts it for real, and checks three
rules: no image is lost, a group moves as one, and a second run changes nothing. A made-up photo can
be the camera's, a screenshot or a picture with no tags, and it can have no date. It can bring a
RAW, a Live Photo video, an edited copy, an `.AAE` and `.XMP` files, and its extension can be in
either case.

The default run tries 100 folders per test. After a change to the planner, search longer:

```sh
HYPOTHESIS_PROFILE=thorough uv run pytest tests/test_properties.py
```

Hypothesis keeps each failing folder in `.hypothesis/` and tries it first on the next run.

### A disk that minds case

macOS ignores the case of a name, and Linux does not. Some planner bugs show only on a disk that
minds case, so after a change to the planner run the tests on one too. On macOS, make a small
case-sensitive volume:

```sh
hdiutil create -size 2g -type SPARSE -fs "Case-sensitive APFS" -volname cs ~/cs.sparseimage
hdiutil attach ~/cs.sparseimage
mkdir /Volumes/cs/work
HYPOTHESIS_PROFILE=thorough uv run pytest tests/test_properties.py --basetemp=/Volumes/cs/work/pytest
hdiutil detach /Volumes/cs
```

pytest deletes the `--basetemp` folder before each run. So give it a folder inside the volume, never
the volume itself. A test that needs such a disk, such as
`test_a_file_that_leaves_frees_only_its_own_name`, skips on a disk that ignores case. CI runs it on
Linux.

### End-to-end tests

The end-to-end tests run the real exiftool, and they carry the `integration` marker. If exiftool is
missing, they skip. If `TIDYMEDIA_REQUIRE_EXIFTOOL=1` is set, a missing exiftool fails them instead,
as it does in CI. To run only these tests:

```sh
uv run pytest -m integration
```

### Mutation testing

Coverage tells you which lines a test runs. It cannot tell you whether a test catches a wrong line.
[mutmut](https://mutmut.readthedocs.io) makes small changes to the code, one at a time (a mutant),
and runs the tests against each one. A mutant that no test catches shows a gap in the assertions.

Commit your changes before a run, so `git status` shows any file that a mutant changed. The tests
work only in `tmp_path`, but a mutant can change where the code writes.

```sh
uv run poe mutate                    # Every module: a few minutes
uv run poe mutate "tidymedia.plan*" # One module
uv run --group test --group mutation mutmut results             # The mutants that survived
uv run --group test --group mutation mutmut show <mutant-name>  # One mutant as a diff
```

mutmut runs the suite against a copy of the code under `mutants/`, which git ignores. If you change
a test, delete `mutants/` before the next run, or mutmut uses the old copy.

mutmut runs one test process per CPU. Parallel runs can report a mutant as a survivor that a run on
its own catches. If a survivor looks impossible, run it alone with `mutmut run <mutant-name>`, or
run the whole set with `--max-children 1`, which takes several times as long.

Not every survivor is a gap. A mutant that gives the same result in another way is equivalent, and
no test can catch it. If the mutant changes what the code does, add a test that catches it.

## Releases

`publish.yml` publishes a release. It stores no token: PyPI and TestPyPI trust the workflow itself.

1. Set the version in `pyproject.toml` with `uv version <version>`, which updates `uv.lock` too.
2. In `CHANGELOG.md`, move the entries under `Unreleased` to a heading with the version and the
   date.
3. Commit, and push `main`.
4. Push the tag `v<version>`. The workflow runs the tests, builds the package, starts the built
   command, and uploads the package to TestPyPI.
5. Make a GitHub release from the tag. The same checks run again, and the package goes to PyPI.

The workflow stops if the tag, `pyproject.toml` and `CHANGELOG.md` do not name the same version.
PyPI never takes the same version twice, so a mistake in a release needs a new version.

## Commits

Make small commits, one change each, with a subject in the imperative and a body that says why. Run
both checks first. If a hook fails, fix the cause.
