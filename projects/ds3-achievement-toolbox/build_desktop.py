#!/usr/bin/env python3
"""Build a standalone Windows desktop executable. End users do not need Python."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv-build"
SPEC = ROOT / "DS3AchievementToolbox.spec"
WORKSPACE_ICON = ROOT.parent.parent / "logo" / "app.ico"
PYINSTALLER_SPEC = "pyinstaller>=6.15,<7"
PYWEBVIEW_SPEC = "pywebview>=5.3,<7"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ds3_toolbox import packaged_exe_filename

DIST_EXE = ROOT / "dist" / packaged_exe_filename()


def _venv_python(vdir: Path) -> Path:
    if os.name == "nt":
        return vdir / "Scripts" / "python.exe"
    return vdir / "bin" / "python"


def _has_build_deps(python: Path) -> bool:
    if not python.is_file():
        return False
    res = subprocess.run(
        [str(python), "-c", "import PyInstaller, webview"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0


def _run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=str(ROOT))


def ensure_build_python() -> Path:
    local_py = _venv_python(VENV_DIR)
    if _has_build_deps(local_py):
        return local_py

    if not local_py.is_file():
        print(f"创建打包用虚拟环境：{VENV_DIR}")
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV_DIR)
    _run([str(local_py), "-m", "pip", "install", "--upgrade", "pip"])
    _run([str(local_py), "-m", "pip", "install", PYINSTALLER_SPEC, PYWEBVIEW_SPEC])
    return local_py


def _ensure_dist_exe_writable() -> None:
    if not DIST_EXE.is_file():
        return
    try:
        with DIST_EXE.open("ab"):
            pass
    except OSError as exc:
        raise SystemExit(
            f"无法覆盖 dist\\{DIST_EXE.name}：请先关闭正在运行的工具，再重新打包。"
        ) from exc


def build() -> Path:
    if os.name != "nt":
        raise SystemExit("独立桌面程序目前只打包 Windows 版本。")
    if not SPEC.is_file():
        raise SystemExit(f"未找到打包配置：{SPEC}")
    if not WORKSPACE_ICON.is_file():
        raise SystemExit(f"未找到工作区共用图标：{WORKSPACE_ICON}")

    from prepare_icons import bundled_ui_icons_ready, prepare_bundled_icons

    try:
        prepare_bundled_icons()
    except Exception as exc:
        raise SystemExit(f"无法准备内置界面图标：{exc}") from exc
    if not bundled_ui_icons_ready():
        raise SystemExit("内置界面图标不完整，已停止打包。")

    python = ensure_build_python()
    _ensure_dist_exe_writable()
    for leftover in (ROOT / "build", ROOT / "dist"):
        if leftover.exists():
            try:
                shutil.rmtree(leftover)
            except OSError as exc:
                raise SystemExit(
                    f"无法清空 {leftover}：请先关闭正在运行的工具箱或占用该目录的程序，再重新打包。"
                ) from exc

    _run(
        [
            str(python),
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(SPEC),
        ]
    )
    if not DIST_EXE.is_file():
        raise SystemExit(f"打包完成但未找到输出文件：{DIST_EXE}")
    size_mb = DIST_EXE.stat().st_size / (1024 * 1024)
    print(f"已生成独立桌面程序：{DIST_EXE}（{size_mb:.1f} MB）")
    print("最终用户只需双击该 exe，无需安装 Python 或其他运行库。")
    print("请勿将生成的 Data0.bdt 或游戏本体文件对外分发。")
    return DIST_EXE


def main() -> int:
    build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
