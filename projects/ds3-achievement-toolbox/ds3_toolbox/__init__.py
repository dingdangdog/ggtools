"""Dark Souls III Achievement Toolbox.

Unified read-only achievement tracker, in-game guide overlay, and optional
offline drop-rate helper for Dark Souls III.
"""

__version__ = "0.0.1"
PACKAGED_EXE_BASENAME = "DS3AchievementGuide"


def packaged_exe_stem() -> str:
    """Return the PyInstaller exe name without the .exe suffix."""
    return f"{PACKAGED_EXE_BASENAME}-{__version__}"


def packaged_exe_filename() -> str:
    """Return the packaged Windows exe filename, including the version."""
    return f"{packaged_exe_stem()}.exe"
