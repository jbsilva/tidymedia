"""
Domain exceptions raised by library modules.

The command line in ``main.py`` turns them into exit codes, so no library module calls ``sys.exit``.
"""


class TidymediaError(Exception):
    """Base for all tidymedia domain errors."""


class ExiftoolError(TidymediaError):
    """Exiftool is missing, or it failed without reading a single file."""


class ConflictError(TidymediaError):
    """A target the plan found free was taken by the time the move ran."""
