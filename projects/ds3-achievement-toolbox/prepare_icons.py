#!/usr/bin/env python3
"""Collect UI icons into bundled assets so packaged builds do not depend on the user PC."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ds3_toolbox.drop.game_icons import (  # noqa: E402
    bundled_covenant_icons_ready,
    collect_bundled_covenant_icons,
    game_dir_from_data0,
)
from ds3_toolbox.icon_optimize import (  # noqa: E402
    bundled_item_icons_fit,
    optimize_bundled_item_icons,
)
from ds3_toolbox.drop.locate import find_ds3_data0_candidates  # noqa: E402
from ds3_toolbox.guide.steam_icons import (  # noqa: E402
    bundled_achievement_icons_ready,
    collect_bundled_achievement_icons,
)
from ds3_toolbox.gear.catalog import all_gear_items, load_gear_catalog  # noqa: E402
from ds3_toolbox.gear.icons import bundled_gear_icons_ready  # noqa: E402
from ds3_toolbox.gear.prepare import catalog_json_path, prepare_bundled_gear
from ds3_toolbox.keyitems.catalog import all_key_items, load_key_catalog
from ds3_toolbox.keyitems.icons import bundled_key_icons_ready
from ds3_toolbox.keyitems.prepare import catalog_json_path as key_catalog_json_path
from ds3_toolbox.keyitems.prepare import prepare_bundled_keys  # noqa: E402


def bundled_ui_icons_ready() -> bool:
    return (
        bundled_achievement_icons_ready()
        and bundled_covenant_icons_ready()
        and catalog_json_path().is_file()
        and bundled_gear_icons_ready()
        and key_catalog_json_path().is_file()
        and bundled_key_icons_ready()
        and bundled_item_icons_fit()
    )


def prepare_bundled_icons(*, force: bool = False) -> None:
    changed = optimize_bundled_item_icons()
    if changed:
        print(f"已压缩 {changed} 个物品图标，便于界面显示并减小打包体积。")

    if bundled_ui_icons_ready() and not force:
        print("内置界面图标已齐全，跳过收集。")
        return

    if force or not bundled_achievement_icons_ready():
        print("正在收集 Steam 官方成就图标…")
        dest = collect_bundled_achievement_icons()
        print(f"已写入成就图标：{dest}")

    if force or not bundled_covenant_icons_ready():
        print("正在从本机游戏收集誓约物图标…")
        candidates = find_ds3_data0_candidates()
        game_dir = game_dir_from_data0(candidates[0]) if candidates else None
        dest = collect_bundled_covenant_icons(game_dir)
        print(f"已写入誓约物图标：{dest}")

    if force or not catalog_json_path().is_file() or not bundled_gear_icons_ready():
        print("正在从本机游戏收集剧情装备目录与图标…")
        catalog_path, icon_dir = prepare_bundled_gear(force=force)
        load_gear_catalog.cache_clear()
        print(f"已写入装备目录：{catalog_path}")
        print(f"已写入装备图标：{icon_dir}（{len(all_gear_items())} 件）")

    if force or not key_catalog_json_path().is_file() or not bundled_key_icons_ready():
        print("正在从本机游戏收集重要道具目录与图标…")
        catalog_path, icon_dir = prepare_bundled_keys(force=force)
        load_key_catalog.cache_clear()
        print(f"已写入重要道具目录：{catalog_path}")
        print(f"已写入重要道具图标：{icon_dir}（{len(all_key_items())} 件）")

    changed = optimize_bundled_item_icons()
    if changed:
        print(f"已压缩 {changed} 个物品图标，便于界面显示并减小打包体积。")

    if not bundled_ui_icons_ready():
        raise SystemExit("界面图标仍不完整，无法打包。")


def main() -> int:
    force = "--force" in sys.argv[1:]
    try:
        prepare_bundled_icons(force=force)
    except Exception as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
