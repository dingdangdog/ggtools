"""Command-line interface for the DS3 achievement guide."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys

from .overlay import run_overlay
from .tracker import build_report, format_report_text

_CLI_FLAGS = {"--dump", "--all", "--help", "-h", "--save", "--slot"}


def _argv_list(argv: list[str] | None) -> list[str]:
    return list(sys.argv[1:] if argv is None else argv)


def _wants_cli(argv: list[str] | None) -> bool:
    args = _argv_list(argv)
    if any(item in _CLI_FLAGS or item.startswith("--save=") or item.startswith("--slot=") for item in args):
        return True
    return False


def _valid_handle(handle: object) -> bool:
    if handle is None:
        return False
    value = int(handle)
    return value not in (0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF)


def _open_std_handle(handle: int, mode: str):
    import msvcrt

    flags = os.O_RDONLY if "r" in mode else os.O_WRONLY
    fd = msvcrt.open_osfhandle(int(handle), flags)
    if "r" in mode:
        return os.fdopen(fd, mode, encoding="utf-8", errors="replace")
    return os.fdopen(fd, mode, encoding="utf-8", errors="replace", buffering=1)


def _ensure_stdio(*, cli_mode: bool) -> None:
    """Prepare stdout for windowed frozen builds.

    GUI launches keep no console. ``--dump`` / ``--help`` reuse redirected
    pipes when present, otherwise attach to the parent console.
    """
    frozen = bool(getattr(sys, "frozen", False))
    if not frozen and sys.stdout is not None and sys.stderr is not None:
        return

    if not cli_mode:
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")
        return

    if sys.platform == "win32":
        kernel32 = ctypes.windll.kernel32
        kernel32.GetStdHandle.argtypes = [ctypes.c_int]
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetFileType.argtypes = [ctypes.c_void_p]
        kernel32.GetFileType.restype = wintypes.DWORD

        stdout_handle = kernel32.GetStdHandle(-11)
        stderr_handle = kernel32.GetStdHandle(-12)
        stdin_handle = kernel32.GetStdHandle(-10)
        stdout_type = int(kernel32.GetFileType(stdout_handle)) if _valid_handle(stdout_handle) else 0
        # FILE_TYPE_DISK = 1, FILE_TYPE_PIPE = 3: honor shell redirection.
        if stdout_type in (1, 3):
            try:
                sys.stdout = _open_std_handle(int(stdout_handle), "w")
                if _valid_handle(stderr_handle):
                    sys.stderr = _open_std_handle(int(stderr_handle), "w")
                else:
                    sys.stderr = sys.stdout
                if _valid_handle(stdin_handle):
                    sys.stdin = _open_std_handle(int(stdin_handle), "r")
                return
            except OSError:
                pass

        attached = bool(kernel32.AttachConsole(-1))
        if not attached:
            kernel32.AllocConsole()
        try:
            kernel32.SetConsoleOutputCP(65001)
            kernel32.SetConsoleCP(65001)
        except Exception:
            pass
        try:
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            sys.stdin = open("CONIN$", "r", encoding="utf-8", errors="replace")
            return
        except OSError:
            pass

    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _ensure_stdio(cli_mode=_wants_cli(argv))
    parser = argparse.ArgumentParser(description="黑暗之魂 3 全成就游戏内指引（只读）")
    parser.add_argument("--dump", action="store_true", help="在命令行打印成就与收集缺口")
    parser.add_argument("--all", action="store_true", help="与 --dump 一起使用，打印全部成就而不只是未完成项")
    parser.add_argument("--mini", action="store_true", help="启动时直接进入右上角迷你穿透悬浮模式")
    parser.add_argument("--save", type=str, default="", help="指定 DS30000.sl2 路径")
    parser.add_argument("--slot", type=int, default=None, help="角色栏编号，从 0 开始")
    args = parser.parse_args(argv)

    if args.dump:
        save = Path(args.save) if args.save else None
        report = build_report(save_path=save, slot_index=args.slot)
        sys.stdout.write(format_report_text(report, only_missing=not args.all))
        return 0

    run_overlay(start_mini=args.mini)
    return 0
