"""
``tidymedia``: sort photos and videos into date folders, with everything that belongs to them.

The version is read from the installed distribution metadata so there is a single source of truth
(``[project].version`` in ``pyproject.toml``). No module hardcodes the version string.
"""

from importlib.metadata import PackageNotFoundError, version


try:
    __version__ = version("tidymedia")
except PackageNotFoundError:  # pragma: no cover - only when run from a non-installed tree
    __version__ = "0.0.0+unknown"


__all__ = ["__version__"]
