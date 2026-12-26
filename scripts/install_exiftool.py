#!/usr/bin/env python3
# ruff: noqa: T201 - print() is how this CI script hands back the folder it made.
"""
Install a pinned exiftool for CI, checked against its published SHA-256.

The runner images ship no exiftool, so the tests that run the real program would fail with
TIDYMEDIA_REQUIRE_EXIFTOOL=1. This downloads one fixed release, refuses it if the checksum differs,
unpacks it under *dest*, and prints the folder that holds the ``exiftool`` program. In GitHub
Actions it also adds that folder to ``GITHUB_PATH``.

python scripts/install_exiftool.py [dest]

Linux and macOS get the Perl distribution, and both runners have Perl.
"""

import hashlib
import os
import sys
import tarfile
import urllib.request
from pathlib import Path


VERSION = "13.64"
# From https://exiftool.org/checksums.txt for this version.
SHA256 = "dcb9f6be1f6705ee826a92d1522e3fec1d0b3749cdc061b03c46873d5fe204fc"
# exiftool.org keeps only the newest release. SourceForge keeps every one, so a pin stays valid.
_URL = "https://sourceforge.net/projects/exiftool/files/{name}/download"
_TIMEOUT_SECONDS = 120


def _download(name: str, dest: Path) -> Path:
    """Fetch *name* into *dest* and return its path, or exit if the checksum does not match."""
    target = dest / name
    url = _URL.format(name=name)
    # The URL is a fixed https address, never a file: or custom scheme.
    with urllib.request.urlopen(url, timeout=_TIMEOUT_SECONDS) as response:  # noqa: S310  # nosec B310
        target.write_bytes(response.read())
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != SHA256:
        target.unlink()
        sys.exit(f"checksum mismatch for {name}: expected {SHA256}, got {actual}")
    return target


def main() -> int:
    """Install exiftool under the folder named on the command line (default: ``.exiftool``)."""
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else ".exiftool").resolve()
    dest.mkdir(parents=True, exist_ok=True)
    archive = _download(f"Image-ExifTool-{VERSION}.tar.gz", dest)
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter="data")
    folder = dest / f"Image-ExifTool-{VERSION}"
    (folder / "exiftool").chmod(0o755)
    print(folder)
    if github_path := os.environ.get("GITHUB_PATH"):
        with Path(github_path).open("a", encoding="utf-8") as fh:
            fh.write(f"{folder}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
