# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: standalone windowed desktop build of the DS3 drop tool."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

WORKSPACE_ICON = Path(SPECPATH).resolve().parents[1] / "logo" / "app.ico"
if not WORKSPACE_ICON.is_file():
    raise SystemExit(f"未找到工作区共用图标：{WORKSPACE_ICON}")

datas = [
    ("mod_template/modengine.ini", "mod_template"),
    (str(WORKSPACE_ICON), "."),
]
binaries = []
hiddenimports = [
    "winreg",
    "tkinter",
    "tkinter.ttk",
    "tkinter.font",
    "tkinter.filedialog",
    "tkinter.messagebox",
]
tk_datas, tk_binaries, tk_hidden = collect_all("tkinter")
datas += tk_datas
binaries += tk_binaries
hiddenimports += tk_hidden

a = Analysis(
    ["ds3_guaranteed_drop.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="DS3誓约掉落工具",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(WORKSPACE_ICON),
)
