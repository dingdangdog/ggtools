#!/usr/bin/env python3
"""Entry point for Dark Souls III Guaranteed Item Drop Mod Generator."""

import ctypes
import os
import sys


def _enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_dpi_awareness()

from ds3_drop_mod.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
