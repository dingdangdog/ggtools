# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: standalone windowed desktop build of DS3 Achievement Toolbox (WebView2 UI)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

WORKSPACE_ICON = Path(SPECPATH).resolve().parents[1] / "logo" / "app.ico"
if not WORKSPACE_ICON.is_file():
    raise SystemExit(f"未找到工作区共用图标：{WORKSPACE_ICON}")

datas = [
    ("mod_template/modengine.ini", "mod_template"),
    ("ds3_toolbox/ui/web", "ds3_toolbox/ui/web"),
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
    "bottle",
    "proxy_tools",
    "clr",
    "clr_loader",
    "pythonnet",
    "webview",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
]

for pkg in ("tkinter", "webview", "clr_loader", "pythonnet"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

a = Analysis(
    ["ds3_achievement_toolbox.py"],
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
    name="DS3全成就工具箱",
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
