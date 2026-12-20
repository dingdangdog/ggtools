# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: standalone windowed desktop build of DS3 Achievement Toolbox (WebView2 UI)."""

from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ds3_toolbox import packaged_exe_stem

WORKSPACE_ICON = ROOT.parents[1] / "logo" / "app.ico"
if not WORKSPACE_ICON.is_file():
    raise SystemExit(f"未找到工作区共用图标：{WORKSPACE_ICON}")

WEB_ASSETS = ROOT / "ds3_toolbox" / "ui" / "web" / "assets"
ACH_ICON_DIR = WEB_ASSETS / "achievements"
COV_ICON_DIR = WEB_ASSETS / "covenant"
missing_icons = []
if not (ACH_ICON_DIR / "locked.jpg").is_file():
    missing_icons.append(str(ACH_ICON_DIR / "locked.jpg"))
for index in range(43):
    icon_path = ACH_ICON_DIR / f"ACH{index:02d}.jpg"
    if not icon_path.is_file():
        missing_icons.append(str(icon_path))
for key in ("concord", "shackle", "sunlight", "swordgrass", "dregs", "tongue", "ornament"):
    icon_path = COV_ICON_DIR / f"{key}.png"
    if not icon_path.is_file():
        missing_icons.append(str(icon_path))
GEAR_CATALOG = ROOT / "ds3_toolbox" / "data" / "gear_catalog.json"
GEAR_ICON_DIR = WEB_ASSETS / "gear"
if not GEAR_CATALOG.is_file():
    missing_icons.append(str(GEAR_CATALOG))
elif GEAR_ICON_DIR.is_dir():
    import json as _json
    gear_items = _json.loads(GEAR_CATALOG.read_text(encoding="utf-8")).get("items", [])
    for row in gear_items:
        icon_path = GEAR_ICON_DIR / f"{row['category']}_{row['item_id']}.png"
        if not icon_path.is_file():
            missing_icons.append(str(icon_path))
else:
    missing_icons.append(str(GEAR_ICON_DIR))
KEY_CATALOG = ROOT / "ds3_toolbox" / "data" / "key_catalog.json"
KEY_ICON_DIR = WEB_ASSETS / "keys"
if not KEY_CATALOG.is_file():
    missing_icons.append(str(KEY_CATALOG))
elif KEY_ICON_DIR.is_dir():
    import json as _json
    key_items = _json.loads(KEY_CATALOG.read_text(encoding="utf-8")).get("items", [])
    for row in key_items:
        icon_path = KEY_ICON_DIR / f"{row['category']}_{row['item_id']}.png"
        if not icon_path.is_file():
            missing_icons.append(str(icon_path))
else:
    missing_icons.append(str(KEY_ICON_DIR))
if missing_icons:
    raise SystemExit(
        "打包前必须先把成就图标、誓约物图标、剧情装备图标和重要道具图标写入内置资源。"
        "请运行 python prepare_icons.py。缺少：\n- " + "\n- ".join(missing_icons[:20])
    )

datas = [
    ("mod_template/modengine.ini", "mod_template"),
    ("ds3_toolbox/ui/web", "ds3_toolbox/ui/web"),
    ("ds3_toolbox/locales", "ds3_toolbox/locales"),
    ("ds3_toolbox/data", "ds3_toolbox/data"),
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
    name=packaged_exe_stem(),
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
