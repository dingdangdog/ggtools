"""Integration tests for DS3 Achievement Toolbox linkage and UI smoke validation."""

from __future__ import annotations

import unittest
from pathlib import Path

from ds3_toolbox.covenant_link import (
    COVENANT_REWARD_LINKS,
    analyze_covenant_needs,
    is_covenant_related_achievement,
    link_for_item,
    recommended_covenant_keys,
)
from ds3_toolbox.drop.game_icons import (
    bundled_covenant_icons_ready,
    game_dir_from_data0,
    load_covenant_icon_sources,
)
from ds3_toolbox.guide.steam_icons import bundled_achievement_icons_ready
from ds3_toolbox.paths import web_ui_dir
from ds3_toolbox.ui.win32_overlay import get_monitor_bounds
from ds3_toolbox.drop.item_lot import COVENANT_BY_KEY, COVENANT_ITEMS
from ds3_toolbox.drop.locate import find_ds3_data0_candidates, resolve_ds3_game_exe
from ds3_toolbox.guide.catalog import ACHIEVEMENTS, COLLECTIBLES_BY_CATEGORY
from ds3_toolbox.guide.tracker import AchievementStatus, CollectibleStatus, GuideReport


class CovenantLinkTests(unittest.TestCase):
    def test_all_reward_links_point_to_valid_catalog_items_and_covenants(self) -> None:
        all_items = {
            item.item_id: item
            for group in COLLECTIBLES_BY_CATEGORY.values()
            for item in group
        }
        ach_ids = {a.ach_id for a in ACHIEVEMENTS}
        for link in COVENANT_REWARD_LINKS:
            self.assertIn(link.item_id, all_items)
            self.assertIn(link.ach_id, ach_ids)
            self.assertIn(link.covenant_key, COVENANT_BY_KEY)
            self.assertGreater(link.required_count, 0)
            self.assertEqual(link_for_item(link.item_id), link)

    def test_analyze_covenant_needs_tracks_only_unfinished_achievements(self) -> None:
        # Build synthetic report: ACH12 (Miracles) unlocked, ACH13 (Rings) locked missing Wolf Ring,
        # ACH14 (Gestures) locked missing Proper Bow.
        ring_by_id = {c.item_id: c for c in COLLECTIBLES_BY_CATEGORY["ring"]}
        miracle_by_id = {c.item_id: c for c in COLLECTIBLES_BY_CATEGORY["miracle"]}
        gesture_by_id = {c.item_id: c for c in COLLECTIBLES_BY_CATEGORY["gesture"]}

        statuses = []
        for ach in ACHIEVEMENTS:
            if ach.ach_id == "ACH12":
                # Steam unlocked -> even if Darkmoon Blade were listed missing, it shouldn't trigger farming
                statuses.append(
                    AchievementStatus(
                        definition=ach,
                        steam=None,
                        unlocked=True,
                        missing=[CollectibleStatus(miracle_by_id[0x4036CB58], False, "存档")],
                    )
                )
            elif ach.ach_id == "ACH13":
                statuses.append(
                    AchievementStatus(
                        definition=ach,
                        steam=None,
                        unlocked=False,
                        missing=[CollectibleStatus(ring_by_id[0x20004EDE], False, "存档")],  # Wolf Ring
                    )
                )
            elif ach.ach_id == "ACH14":
                statuses.append(
                    AchievementStatus(
                        definition=ach,
                        steam=None,
                        unlocked=False,
                        missing=[CollectibleStatus(gesture_by_id[0x40002335], False, "存档动作表")],  # Proper Bow
                    )
                )
            else:
                statuses.append(AchievementStatus(definition=ach, steam=None, unlocked=True))

        report = GuideReport(
            save_path=None,
            character=None,
            characters=[],
            steam_available=True,
            steam_error="",
            achievements=statuses,
            unlocked_count=41,
        )

        needs = analyze_covenant_needs(report)
        self.assertEqual(recommended_covenant_keys(report), ["swordgrass", "tongue"])
        self.assertFalse(needs["concord"].needed_for_achievement)
        self.assertTrue(needs["swordgrass"].needed_for_achievement)
        self.assertEqual(needs["swordgrass"].required_count, 30)
        self.assertTrue(needs["tongue"].needed_for_achievement)
        self.assertEqual(needs["tongue"].required_count, 1)
        self.assertTrue(needs["ornament"].is_dlc_only)
        self.assertTrue(is_covenant_related_achievement("ACH13"))
        self.assertTrue(is_covenant_related_achievement("ACH20"))


class ToolboxUISmokeTests(unittest.TestCase):
    def test_ui_instantiates_all_tabs_and_mini_hud(self) -> None:
        try:
            from ds3_toolbox.ui.app import ToolboxApp
        except Exception as exc:
            self.skipTest(f"Tk unavailable: {exc}")

        app = ToolboxApp(start_mini=False, initial_tab="overview")
        try:
            for tab in ("overview", "guide", "drop", "overlay"):
                app.switch_tab(tab)
                app.root.update_idletasks()
                self.assertEqual(app.active_tab, tab)

            # Jump from guide to drop with specific covenant selection
            app._open_drop_with_covenants(["concord", "swordgrass"])
            self.assertEqual(app.active_tab, "drop")
            self.assertTrue(app.drop_view.selected_covenants["concord"])
            self.assertTrue(app.drop_view.selected_covenants["swordgrass"])
            self.assertFalse(app.drop_view.selected_covenants["shackle"])

            # Switch to mini HUD and back
            app.switch_mode("mini")
            app.root.update_idletasks()
            self.assertEqual(app.mode, "mini")
            _, work = get_monitor_bounds()
            wl, wt, wr, _wb = work
            hud_x = app.mini_hud.win.winfo_x()
            hud_y = app.mini_hud.win.winfo_y()
            self.assertGreaterEqual(hud_x, (wl + wr) // 2)
            self.assertLessEqual(hud_y, wt + 48)
            app.switch_mode("drawer")
            app.root.update_idletasks()
            self.assertEqual(app.mode, "drawer")
        finally:
            app._quit()


class WebBridgeTests(unittest.TestCase):
    def test_web_assets_and_controller_payload(self) -> None:
        from ds3_toolbox.ui.web_bridge import ToolboxController, icon_for_achievement

        web_dir = web_ui_dir()
        for rel in (
            "index.html",
            "styles.css",
            "app.js",
            "assets/hero_banner.webp",
            "assets/icon_trophy.png",
            "assets/icon_bonfire.webp",
            "assets/icon_ring.webp",
            "assets/icon_knight.webp",
            "assets/icon_crown.webp",
            "assets/icon_estus.webp",
            "assets/icon_spell.webp",
            "assets/icon_covenant.webp",
            "assets/icon_anvil.webp",
            "assets/icon_overlay.webp",
            "assets/app_logo.png",
            "assets/achievements/locked.jpg",
            "assets/covenant/concord.png",
            "assets/covenant/shackle.png",
            "assets/covenant/sunlight.png",
            "assets/covenant/swordgrass.png",
            "assets/covenant/dregs.png",
            "assets/covenant/tongue.png",
            "assets/covenant/ornament.png",
        ):
            self.assertTrue((web_dir / rel).is_file(), f"Missing web UI asset: {rel}")
        self.assertTrue(bundled_achievement_icons_ready())
        self.assertTrue(bundled_covenant_icons_ready())
        for ach in ACHIEVEMENTS:
            rel = f"assets/achievements/{ach.ach_id}.jpg"
            self.assertTrue((web_dir / rel).is_file(), f"Missing web UI asset: {rel}")

        controller = ToolboxController(initial_tab="overview")
        payload = controller.get_state()
        self.assertEqual(payload["stats"]["total"], 43)
        self.assertEqual(len(payload["achievements"]), 43)
        self.assertEqual(len(payload["collectible_chips"]), 5)
        self.assertEqual(len(payload["covenants"]), 7)

        # Achievement icons are bundled with the app; unlocked uses color, locked uses gray
        for ach in payload["achievements"]:
            icon = ach["icon"]
            expected = (
                f"assets/achievements/{ach['ach_id']}.jpg"
                if ach["unlocked"]
                else "assets/achievements/locked.jpg"
            )
            self.assertEqual(icon, expected)
            self.assertTrue((web_dir / icon).is_file(), f"Missing icon for {ach['ach_id']}")
        self.assertEqual(icon_for_achievement("ACH00", None), "assets/icon_trophy.png")

        # Pin / unpin & prefs toggles work cleanly
        st = controller.toggle_pin("ACH13")
        self.assertEqual(st["explicit_pinned_id"], "ACH13")
        st = controller.toggle_pin("ACH13")
        self.assertIsNone(st["explicit_pinned_id"])

        unfinished = [a["ach_id"] for a in payload["achievements"] if not a["unlocked"]]
        if unfinished:
            first = controller.resolve_pinned_id()
            self.assertIn(first, unfinished)
            nxt = controller.cycle_pinned(1)
            self.assertIn(nxt, unfinished)
            if len(unfinished) > 1:
                self.assertNotEqual(nxt, first)
            prev = controller.cycle_pinned(-1)
            self.assertEqual(prev, first)

        before_top = payload["prefs"]["topmost"]
        st = controller.toggle_topmost()
        self.assertEqual(st["prefs"]["topmost"], not before_top)
        st = controller.toggle_dock()
        self.assertEqual(st["prefs"]["dock_side"], "left")

        # Drop tool lists farmable items without achievement-gap metadata
        for cov in payload["covenants"]:
            self.assertTrue(cov["covenant_name"])
            self.assertNotIn("route", cov)
            self.assertNotIn("needed", cov)
            self.assertNotIn("required_count", cov)
            self.assertNotIn("badge_text", cov)
            icon = cov["icon"]
            self.assertEqual(icon, f"assets/covenant/{cov['key']}.png")
            self.assertTrue((web_dir / icon).is_file(), f"Missing covenant icon: {icon}")

        overlay = payload["overlay"]
        overlay_blob = " ".join(str(v) for v in overlay.values())
        self.assertNotIn("写入本机", overlay_blob)
        self.assertNotIn("GraphicsConfig", overlay_blob)
        self.assertNotIn("DX11", overlay_blob)
        self.assertNotIn("自动无边框", overlay_blob)
        self.assertIn("next_hint", overlay)
        self.assertIn("show_windowed_btn", overlay)
        html_overlay = (web_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("窗口模式才能显示浮窗", html_overlay)
        self.assertIn("铺满屏幕", html_overlay)
        self.assertIn("铺满屏幕（可选）", html_overlay)
        self.assertIn("游戏内浮窗效果预览", html_overlay)
        self.assertIn("浮窗快捷操作", html_overlay)
        self.assertIn("打开浮窗", html_overlay)
        self.assertNotIn("重新检测画面", html_overlay)
        self.assertNotIn("打开 / 收起浮窗", html_overlay)
        self.assertNotIn("直接打开游戏即可", html_overlay)
        self.assertIn("assets/hero_banner.webp", html_overlay)
        self.assertNotIn("overlay_preview.png", html_overlay)
        self.assertNotIn("写入本机分辨率窗口配置", html_overlay)
        self.assertNotIn('id="page-toolbox"', html_overlay)
        self.assertNotIn('id="tool-panel-hub"', html_overlay)
        self.assertNotIn('data-nav="toolbox"', html_overlay)
        self.assertIn('data-nav="drop"', html_overlay)
        self.assertIn('data-nav="save"', html_overlay)
        self.assertIn('data-nav="overlay"', html_overlay)
        self.assertIn('id="page-drop"', html_overlay)
        self.assertIn('id="page-save"', html_overlay)
        self.assertIn('id="page-overlay"', html_overlay)
        self.assertIn("游戏内浮窗工具", html_overlay)
        self.assertIn("道具掉落率修改", html_overlay)
        self.assertIn("存档备份与恢复", html_overlay)
        self.assertIn("创建备份", html_overlay)
        self.assertIn("应用此备份", html_overlay)
        self.assertIn("重新扫描", html_overlay)
        self.assertNotIn("查看此快照", html_overlay)
        self.assertNotIn('id="btn-preview-selected-bk"', html_overlay)
        self.assertNotIn('id="snapshot-preview-bar"', html_overlay)
        self.assertNotIn("严格只读", html_overlay)
        self.assertNotIn("只读", html_overlay)
        self.assertNotIn("一键备份当前存档", html_overlay)
        self.assertNotIn("创建命名备份", html_overlay)
        self.assertNotIn("重新自动扫描", html_overlay)
        self.assertNotIn('id="btn-quick-backup"', html_overlay)
        self.assertIn('id="btn-create-backup"', html_overlay)
        self.assertIn('id="btn-apply-selected-bk"', html_overlay)
        self.assertNotIn("返回工具箱", html_overlay)
        self.assertNotIn("tbx-card-title-line", html_overlay)
        self.assertNotIn("按缺口勾选", html_overlay)
        self.assertNotIn("drop-link-summary", html_overlay)
        self.assertNotIn('id="settings-panel-save"', html_overlay)
        self.assertNotIn('id="drop-filter-tabs"', html_overlay)
        self.assertNotIn('id="drop-detail-route"', html_overlay)
        self.assertNotIn("掉落位置", html_overlay)
        self.assertIn("勾选要改掉率的道具", html_overlay)
        self.assertIn("开启必掉", html_overlay)
        self.assertIn("恢复原版", html_overlay)
        self.assertNotIn("生成 Mod 包", html_overlay)
        self.assertNotIn("只读检查掉率", html_overlay)
        self.assertNotIn('id="drop-detail-box"', html_overlay)
        self.assertNotIn('id="btn-drop-generate"', html_overlay)
        self.assertIn('id="btn-drop-apply"', html_overlay)
        self.assertIn('id="ov-tab-todo" type="button" role="tab" aria-selected="true"', html_overlay)
        self.assertIn('id="btn-launch-game"', html_overlay)
        self.assertIn("启动游戏", html_overlay)
        self.assertIn("hero-action-row", html_overlay)
        self.assertIn("全成就指引工具-黑暗之魂3", html_overlay)
        self.assertIn("game", payload)
        self.assertEqual(bool(payload["game"]["detected"]), resolve_ds3_game_exe() is not None)
        self.assertIn("https://maingamers.com", html_overlay)
        self.assertIn("制作：MainGamers", html_overlay)
        self.assertIn('id="set-lang-select"', html_overlay)
        self.assertIn('data-nav="settings"', html_overlay)
        self.assertIn('id="page-settings"', html_overlay)
        self.assertNotIn('id="set-topmost-btn"', html_overlay)
        self.assertNotIn('id="settings-diag-list"', html_overlay)
        js_default = (web_dir / "app.js").read_text(encoding="utf-8")
        self.assertIn('state.ovTab = remaining === 0 ? "done" : "todo";', js_default)
        self.assertIn("quickModalSelectedKeys", js_default)
        self.assertIn('type="checkbox"', js_default)
        self.assertNotIn('type="radio" name="quick-drop-preset"', js_default)
        self.assertIn("state.dropSelectedCovenants = new Set(allKeys);", js_default)
        self.assertIn('callApi("launch_game")', js_default)
        self.assertIn("btn-launch-game", js_default)
        self.assertIn('id="drop-modal-select-all"', html_overlay)
        self.assertIn('id="drop-modal-select-none"', html_overlay)
        self.assertIn('id="confirm-modal"', html_overlay)
        self.assertNotIn("window.confirm", js_default)
        self.assertIn("showConfirm(", js_default)
        self.assertIn("confirm.game_running_title", js_default)

        # Verify every static $("id") reference in app.js exists in index.html or is dynamically created
        import re

        html_text = (web_dir / "index.html").read_text(encoding="utf-8")
        js_text = (web_dir / "app.js").read_text(encoding="utf-8")
        html_ids = set(re.findall(r'id="([^"]+)"', html_text))
        dyn_ids = set(re.findall(r'id="([^"]+)"', js_text))
        all_known_ids = html_ids | dyn_ids
        referenced_ids = set(re.findall(r'\$\("([^"]+)"\)', js_text))
        missing_ids = sorted(referenced_ids - all_known_ids)
        self.assertEqual(missing_ids, [], f"app.js references missing DOM IDs: {missing_ids}")


class GameIconTests(unittest.TestCase):
    def test_bundled_covenant_icons_do_not_need_game_dir(self) -> None:
        self.assertTrue(bundled_covenant_icons_ready())
        sources = load_covenant_icon_sources(None)
        self.assertEqual(len(sources), len(COVENANT_ITEMS))
        web_dir = web_ui_dir()
        for item in COVENANT_ITEMS:
            self.assertEqual(sources[item.key], f"assets/covenant/{item.key}.png")
            self.assertTrue((web_dir / sources[item.key]).is_file())

    def test_extracts_original_icons_from_local_game_when_present(self) -> None:
        from ds3_toolbox.drop.game_icons import collect_bundled_covenant_icons

        candidates = find_ds3_data0_candidates()
        game_dir = game_dir_from_data0(candidates[0]) if candidates else None
        if game_dir is None:
            self.skipTest("本机未找到黑暗之魂 3 游戏目录")
        dest = collect_bundled_covenant_icons(game_dir)
        for item in COVENANT_ITEMS:
            path = dest / f"{item.key}.png"
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 32)

    def test_bundled_item_icons_are_downscaled_for_ui(self) -> None:
        from ds3_toolbox.gear.icons import bundled_gear_icon_dir
        from ds3_toolbox.icon_optimize import (
            ITEM_ICON_MAX_SIZE,
            bundled_item_icons_fit,
            png_dimensions,
        )
        from ds3_toolbox.keyitems.icons import bundled_key_icon_dir

        self.assertTrue(bundled_item_icons_fit())
        web_dir = web_ui_dir()
        folders = (
            bundled_gear_icon_dir(),
            bundled_key_icon_dir(),
            web_dir / "assets" / "covenant",
        )
        checked = 0
        for folder in folders:
            for path in folder.glob("*.png"):
                width, height = png_dimensions(path.read_bytes())
                self.assertLessEqual(width, ITEM_ICON_MAX_SIZE, path.name)
                self.assertLessEqual(height, ITEM_ICON_MAX_SIZE, path.name)
                checked += 1
        self.assertGreater(checked, 800)

    def test_item_icon_png_downscale_keeps_target_size(self) -> None:
        from ds3_toolbox.drop.game_icons import _rgba_to_png
        from ds3_toolbox.icon_optimize import (
            ITEM_ICON_MAX_SIZE,
            normalize_item_icon_png,
            png_dimensions,
        )

        rgba = bytes([180, 140, 60, 255] * (512 * 512))
        original = _rgba_to_png(512, 512, rgba)
        optimized = normalize_item_icon_png(original)
        width, height = png_dimensions(optimized)
        self.assertEqual((width, height), (ITEM_ICON_MAX_SIZE, ITEM_ICON_MAX_SIZE))
        self.assertLess(len(optimized), len(original))
        self.assertEqual(normalize_item_icon_png(optimized), optimized)


class SaveBackupManagerTests(unittest.TestCase):
    def test_default_save_backup_dir_uses_user_documents(self) -> None:
        from ds3_toolbox.paths import SAVE_BACKUP_FOLDER_NAME, save_backup_dir, user_documents_dir

        documents = user_documents_dir()
        default_dir = save_backup_dir()
        self.assertEqual(default_dir, documents / SAVE_BACKUP_FOLDER_NAME)
        self.assertTrue(documents.is_absolute())

    def test_migrate_legacy_save_backups_into_documents_folder(self) -> None:
        from pathlib import Path
        import json
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager, migrate_legacy_save_backups

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / "save_backups"
            dest = root / "Documents" / "DS3AchievementGuide"
            fake_save = root / "DS30000.sl2"
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 16
            fake_save.write_bytes(original_bytes)

            legacy_mgr = SaveBackupManager(state_root=legacy)
            snap = legacy_mgr.create_snapshot(fake_save, name="旧目录备份")
            migrate_legacy_save_backups(dest, legacy_dirs=[legacy])

            migrated = SaveBackupManager(state_root=dest)
            snaps = migrated.list_snapshots()
            self.assertEqual(len(snaps), 1)
            self.assertEqual(snaps[0].name, "旧目录备份")
            self.assertEqual(snaps[0].snapshot_id, snap.snapshot_id)
            self.assertTrue(Path(snaps[0].file_path).is_file())
            self.assertEqual(Path(snaps[0].file_path).read_bytes(), original_bytes)
            self.assertTrue(str(Path(snaps[0].file_path)).startswith(str(dest)))
            saved = json.loads((dest / "snapshots.json").read_text(encoding="utf-8"))
            self.assertTrue(str(Path(saved[0]["file_path"])).startswith(str(dest)))
            self.assertEqual(Path(migrated.backup_dir).resolve(), dest.resolve())
            self.assertTrue((legacy / snap.snapshot_id / "DS30000.sl2").is_file())

    def test_set_backup_dir_migrates_existing_snapshots(self) -> None:
        from pathlib import Path
        import json
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_root = root / "Documents" / "DS3AchievementGuide"
            new_dir = root / "OtherDrive" / "DS3Backups"
            fake_save = root / "DS30000.sl2"
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 16
            fake_save.write_bytes(original_bytes)

            mgr = SaveBackupManager(state_root=state_root)
            snap = mgr.create_snapshot(fake_save, name="切换前备份")
            old_file = Path(snap.file_path)
            self.assertTrue(old_file.is_file())

            switched = mgr.set_backup_dir(new_dir)
            self.assertEqual(Path(switched).resolve(), new_dir.resolve())
            self.assertEqual(Path(mgr.backup_dir).resolve(), new_dir.resolve())

            snaps = mgr.list_snapshots()
            self.assertEqual(len(snaps), 1)
            self.assertEqual(snaps[0].snapshot_id, snap.snapshot_id)
            self.assertEqual(snaps[0].name, "切换前备份")
            migrated_file = Path(snaps[0].file_path)
            self.assertTrue(migrated_file.is_file())
            self.assertEqual(migrated_file.read_bytes(), original_bytes)
            self.assertTrue(str(migrated_file).startswith(str(new_dir.resolve())))
            self.assertFalse(old_file.exists())
            self.assertFalse((state_root / "snapshots.json").exists())
            self.assertTrue((state_root / "config.json").is_file())
            saved = json.loads((new_dir / "snapshots.json").read_text(encoding="utf-8"))
            self.assertTrue(str(Path(saved[0]["file_path"])).startswith(str(new_dir.resolve())))

            again = mgr.create_snapshot(fake_save, name="切换后备份")
            self.assertTrue(str(Path(again.file_path)).startswith(str(new_dir.resolve())))
            self.assertEqual(len(mgr.list_snapshots()), 2)

    def test_set_backup_dir_merges_into_folder_that_already_has_snapshots(self) -> None:
        from pathlib import Path
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_save = root / "DS30000.sl2"
            fake_save.write_bytes(b"BND4" + b"\x55\x66\x77\x88" * 16)

            current = SaveBackupManager(state_root=root / "current")
            first = current.create_snapshot(fake_save, name="当前目录备份")

            dest_root = root / "dest"
            existing = SaveBackupManager(state_root=dest_root)
            kept = existing.create_snapshot(fake_save, name="目标目录原有备份")

            current.set_backup_dir(dest_root)
            names = {item.name for item in current.list_snapshots()}
            ids = {item.snapshot_id for item in current.list_snapshots()}
            self.assertEqual(names, {"当前目录备份", "目标目录原有备份"})
            self.assertEqual(ids, {first.snapshot_id, kept.snapshot_id})
            for item in current.list_snapshots():
                self.assertTrue(Path(item.file_path).is_file())
                self.assertTrue(str(Path(item.file_path)).startswith(str(dest_root.resolve())))

    def test_recover_stranded_backups_after_previous_folder_switch(self) -> None:
        from pathlib import Path
        import json
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_root = root / "Documents" / "DS3AchievementGuide"
            stranded_dir = root / "CustomBackups"
            fake_save = root / "DS30000.sl2"
            original_bytes = b"BND4" + b"\x99\xaa\xbb\xcc" * 16
            fake_save.write_bytes(original_bytes)

            mgr = SaveBackupManager(state_root=state_root)
            snap = mgr.create_snapshot(fake_save, name="未迁移备份")
            stranded_dir.mkdir(parents=True, exist_ok=True)
            (state_root / "config.json").write_text(
                json.dumps(
                    {
                        "backup_dir": str(stranded_dir),
                        "auto_backup_on_startup": False,
                        "lock_while_game_running": True,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

            recovered = SaveBackupManager(state_root=state_root)
            snaps = recovered.list_snapshots()
            self.assertEqual(len(snaps), 1)
            self.assertEqual(snaps[0].snapshot_id, snap.snapshot_id)
            self.assertEqual(snaps[0].name, "未迁移备份")
            self.assertTrue(Path(snaps[0].file_path).is_file())
            self.assertEqual(Path(snaps[0].file_path).read_bytes(), original_bytes)
            self.assertTrue(str(Path(snaps[0].file_path)).startswith(str(stranded_dir.resolve())))
            self.assertFalse((state_root / snap.snapshot_id).exists())

    def test_read_only_snapshot_lifecycle(self) -> None:
        from pathlib import Path
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_save = root / "0110000112a3b4c5" / "DS30000.sl2"
            fake_save.parent.mkdir(parents=True, exist_ok=True)
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 64
            fake_save.write_bytes(original_bytes)

            mgr = SaveBackupManager(state_root=root / "save_backups")
            snap = mgr.create_snapshot(
                fake_save,
                name="三周目 · 刷暗月前",
                character_name="灰烬大人",
                character_level=128,
                ng_label="三周目",
                unlocked_count=27,
                total_count=43,
            )
            self.assertEqual(snap.name, "三周目 · 刷暗月前")
            self.assertTrue(Path(snap.file_path).is_file())
            self.assertEqual(Path(snap.file_path).read_bytes(), original_bytes)
            self.assertEqual(Path(snap.file_path).parent.name, snap.snapshot_id)
            self.assertNotIn("三周目", Path(snap.file_path).parent.name)
            # Source save untouched
            self.assertEqual(fake_save.read_bytes(), original_bytes)

            # Rename
            renamed = mgr.rename_snapshot(snap.snapshot_id, "三周目 · 已刷完暗月")
            self.assertIsNotNone(renamed)
            self.assertEqual(mgr.list_snapshots()[0].name, "三周目 · 已刷完暗月")

            # Auto-backup deduplicates identical hash
            mgr.update_prefs(auto_backup_on_startup=True, lock_while_game_running=True)
            dup = mgr.ensure_startup_snapshot(fake_save)
            self.assertIsNone(dup)

            # Delete only removes backup file, not source save
            self.assertTrue(mgr.delete_snapshot(snap.snapshot_id))
            self.assertEqual(mgr.list_snapshots(), [])
            self.assertFalse(Path(snap.file_path).exists())
            self.assertTrue(fake_save.is_file())

    def test_apply_snapshot_overwrites_target_save(self) -> None:
        from pathlib import Path
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_save = root / "0110000112a3b4c5" / "DS30000.sl2"
            fake_save.parent.mkdir(parents=True, exist_ok=True)
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 64
            fake_save.write_bytes(original_bytes)

            mgr = SaveBackupManager(state_root=root / "save_backups")
            snap = mgr.create_snapshot(fake_save, name="刷材料前")
            fake_save.write_bytes(b"BND4" + b"\xaa\xbb\xcc\xdd" * 64)

            applied = mgr.apply_snapshot(snap.snapshot_id, fake_save)
            self.assertEqual(applied.snapshot_id, snap.snapshot_id)
            self.assertEqual(fake_save.read_bytes(), original_bytes)
            self.assertEqual(Path(snap.file_path).read_bytes(), original_bytes)

    def test_empty_backup_name_gets_auto_label(self) -> None:
        from pathlib import Path
        import tempfile
        from ds3_toolbox.i18n import reset_for_tests
        from ds3_toolbox.save_backup import SaveBackupManager

        reset_for_tests(locale_code="zh-CN")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_save = root / "DS30000.sl2"
            fake_save.write_bytes(b"BND4" + b"\x00" * 32)
            mgr = SaveBackupManager(state_root=root / "save_backups")
            snap = mgr.create_snapshot(fake_save, name="  ", ng_label="三周目")
            self.assertTrue(snap.name.startswith("三周目 · 备份 "))

    def test_legacy_long_folder_is_renamed_to_snapshot_id(self) -> None:
        from pathlib import Path
        import json
        import tempfile
        from ds3_toolbox.save_backup import SaveBackupManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backup_root = root / "save_backups"
            backup_root.mkdir(parents=True, exist_ok=True)
            fake_save = root / "DS30000.sl2"
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 16
            fake_save.write_bytes(original_bytes)

            legacy_folder = backup_root / "20261220_215436_三周目_刷暗月前_a1b2"
            legacy_folder.mkdir()
            legacy_file = legacy_folder / "DS30000.sl2"
            legacy_file.write_bytes(original_bytes)
            snapshot_id = "bk_legacy01"
            (backup_root / "snapshots.json").write_text(
                json.dumps(
                    [
                        {
                            "snapshot_id": snapshot_id,
                            "name": "三周目 · 刷暗月前",
                            "file_path": str(legacy_file),
                            "source_path": str(fake_save),
                            "created_at": "2026-12-20 21:54",
                            "size_bytes": len(original_bytes),
                            "sha256": "",
                            "character_name": "灰烬大人",
                            "character_level": 128,
                            "ng_label": "三周目",
                            "unlocked_count": 27,
                            "total_count": 43,
                            "is_auto": False,
                        }
                    ],
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

            mgr = SaveBackupManager(state_root=backup_root)
            snaps = mgr.list_snapshots()
            self.assertEqual(len(snaps), 1)
            self.assertEqual(snaps[0].name, "三周目 · 刷暗月前")
            self.assertEqual(Path(snaps[0].file_path).parent.name, snapshot_id)
            self.assertTrue(Path(snaps[0].file_path).is_file())
            self.assertEqual(Path(snaps[0].file_path).read_bytes(), original_bytes)
            self.assertFalse(legacy_folder.exists())
            saved = json.loads((backup_root / "snapshots.json").read_text(encoding="utf-8"))
            self.assertEqual(Path(saved[0]["file_path"]).parent.name, snapshot_id)

    def test_controller_apply_backup_overwrites_custom_save(self) -> None:
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        from ds3_toolbox.ui.web_bridge import ToolboxController

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_save = root / "live" / "DS30000.sl2"
            fake_save.parent.mkdir(parents=True, exist_ok=True)
            original_bytes = b"BND4" + b"\x11\x22\x33\x44" * 32
            fake_save.write_bytes(original_bytes)

            controller = ToolboxController(initial_tab="overview", backup_root=root / "save_backups")
            controller.custom_save_path = fake_save
            created = controller.create_save_backup("测试备份")
            self.assertTrue(created["ok"], created.get("message"))
            snap_id = created["snapshot_id"]

            fake_save.write_bytes(b"BND4" + b"\x55\x66\x77\x88" * 32)
            with patch(
                "ds3_toolbox.ui.web_bridge.describe_ds3_overlay_setup",
                return_value={"game_running": False},
            ):
                applied = controller.apply_save_backup(snap_id)
            self.assertTrue(applied["ok"], applied.get("message"))
            self.assertEqual(fake_save.read_bytes(), original_bytes)


class LocaleCatalogTests(unittest.TestCase):
    def test_supported_locales_share_keys_and_product_titles(self) -> None:
        import json
        from pathlib import Path

        from ds3_toolbox.i18n import reset_for_tests, t

        locale_dir = Path(__file__).resolve().parents[1] / "ds3_toolbox" / "locales"
        catalogs = {
            code: json.loads((locale_dir / f"{code}.json").read_text(encoding="utf-8"))
            for code in ("zh-CN", "ja", "en")
        }
        key_sets = {code: set(data) for code, data in catalogs.items()}
        self.assertEqual(key_sets["zh-CN"], key_sets["ja"])
        self.assertEqual(key_sets["zh-CN"], key_sets["en"])
        self.assertEqual(catalogs["zh-CN"]["app.title"], "全成就指引工具-黑暗之魂3")
        self.assertEqual(catalogs["en"]["app.title"], "Achievement Guide - Dark Souls III")
        self.assertEqual(catalogs["ja"]["app.title"], "全実績ガイドツール-ダークソウル3")
        self.assertIn("MainGamers", catalogs["zh-CN"]["about.credit"])
        self.assertIn("MainGamers", catalogs["en"]["about.site_body"])
        for value in catalogs["zh-CN"].values():
            self.assertNotIn("只读", value)
        for value in catalogs["en"].values():
            self.assertNotIn("read-only", value.lower())
        for value in catalogs["ja"].values():
            self.assertNotIn("読み取り専用", value)

        reset_for_tests(locale_code="en")
        self.assertEqual(t("app.window_title"), "Achievement Guide - Dark Souls III")
        reset_for_tests(locale_code="ja")
        self.assertEqual(t("app.window_title"), "全実績ガイドツール-ダークソウル3")


class GlobalHotkeySourceTests(unittest.TestCase):
    def test_desktop_shells_poll_f5_f8_f9_f10_globally(self) -> None:
        from pathlib import Path

        from ds3_toolbox.ui.win32_overlay import VK_F5, VK_F6, VK_F7, VK_F8, VK_F9, VK_F10

        self.assertEqual((VK_F5, VK_F6, VK_F7, VK_F8, VK_F9, VK_F10), (0x74, 0x75, 0x76, 0x77, 0x78, 0x79))
        root = Path(__file__).resolve().parents[1] / "ds3_toolbox" / "ui"
        webview_src = (root / "webview_app.py").read_text(encoding="utf-8")
        tk_src = (root / "app.py").read_text(encoding="utf-8")
        js_src = (root / "web" / "app.js").read_text(encoding="utf-8")
        for src in (webview_src, tk_src):
            self.assertIn("is_key_down(VK_F5)", src)
            self.assertIn("is_key_down(VK_F6)", src)
            self.assertIn("is_key_down(VK_F7)", src)
            self.assertIn("is_key_down(VK_F8)", src)
            self.assertIn("is_key_down(VK_F9)", src)
            self.assertIn("is_key_down(VK_F10)", src)
        self.assertIn("_cycle_hud_achievement(-1)", webview_src)
        self.assertIn("_cycle_hud_achievement(1)", webview_src)
        self.assertIn("self._cycle_pinned(-1)", tk_src)
        self.assertIn("self._cycle_pinned(1)", tk_src)
        self.assertNotIn('self.root.bind("<F5>"', tk_src)
        self.assertIn('e.key === "F5"', js_src)
        f5_block = js_src.split('e.key === "F5"', 1)[1][:180]
        self.assertIn("e.preventDefault();", f5_block)
        self.assertNotIn("callApi(", f5_block)

    def test_switching_back_to_drawer_activates_main_window(self) -> None:
        from pathlib import Path

        from ds3_toolbox.ui.win32_overlay import activate_window

        self.assertFalse(activate_window(0))
        root = Path(__file__).resolve().parents[1] / "ds3_toolbox" / "ui"
        webview_src = (root / "webview_app.py").read_text(encoding="utf-8")
        tk_src = (root / "app.py").read_text(encoding="utf-8")
        overlay_src = (root / "win32_overlay.py").read_text(encoding="utf-8")
        self.assertIn("def activate_window(", overlay_src)
        self.assertIn("SetForegroundWindow", overlay_src)
        self.assertIn("AttachThreadInput", overlay_src)
        self.assertIn("self._focus_main_window()", webview_src)
        self.assertIn("activate_window(get_root_hwnd(self.root))", tk_src)


class LaunchGameTests(unittest.TestCase):
    def test_resolve_requires_local_exe_beside_data0(self) -> None:
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            data0 = root / "Data0.bdt"
            data0.write_bytes(b"fake")
            with patch("ds3_toolbox.drop.locate.find_ds3_exe_candidates", return_value=[]):
                self.assertIsNone(resolve_ds3_game_exe(data0))
                self.assertIsNone(resolve_ds3_game_exe(root / "missing" / "Data0.bdt"))
            exe = root / "DarkSoulsIII.exe"
            exe.write_bytes(b"fake")
            self.assertEqual(resolve_ds3_game_exe(data0), exe)

    def test_launch_game_refuses_when_install_missing(self) -> None:
        from unittest.mock import patch

        from ds3_toolbox.ui.web_bridge import ToolboxController

        controller = ToolboxController(initial_tab="overview")
        with patch("ds3_toolbox.ui.web_bridge.launch_local_ds3", return_value=(False, None, "missing")):
            with patch.object(controller, "_rescan_game_install"):
                result = controller.launch_game()
        self.assertFalse(result["ok"])
        self.assertTrue(result["message"])

    def test_launch_game_starts_when_install_present(self) -> None:
        from pathlib import Path
        from unittest.mock import patch

        from ds3_toolbox.ui.web_bridge import ToolboxController

        controller = ToolboxController(initial_tab="overview")
        fake_exe = Path("C:/Games/DARK SOULS III/Game/DarkSoulsIII.exe")
        with patch("ds3_toolbox.ui.web_bridge.launch_local_ds3", return_value=(True, fake_exe, "steam")):
            with patch.object(controller, "_rescan_game_install"):
                result = controller.launch_game()
        self.assertTrue(result["ok"])
        self.assertIn("game", result["state"])


class AppVersionTests(unittest.TestCase):
    def test_app_version_is_semver_and_html_placeholders_match(self) -> None:
        from pathlib import Path

        from ds3_toolbox import __version__

        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        html = (
            Path(__file__).resolve().parents[1] / "ds3_toolbox" / "ui" / "web" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn(f'id="app-version">v{__version__}<', html)
        self.assertIn(f"版本 v{__version__}", html)

    def test_packaged_exe_filename_includes_version(self) -> None:
        from pathlib import Path

        from ds3_toolbox import __version__, packaged_exe_filename, packaged_exe_stem

        self.assertEqual(packaged_exe_stem(), f"DS3AchievementGuide-{__version__}")
        self.assertEqual(packaged_exe_filename(), f"DS3AchievementGuide-{__version__}.exe")
        spec = (
            Path(__file__).resolve().parents[1] / "DS3AchievementToolbox.spec"
        ).read_text(encoding="utf-8")
        self.assertIn("packaged_exe_stem()", spec)
        self.assertNotIn('name="DS3AchievementGuide"', spec)


class GearCollectionTests(unittest.TestCase):
    def test_catalog_covers_story_gear_and_guides(self) -> None:
        from ds3_toolbox.gear.catalog import all_gear_items, catalog_counts
        from ds3_toolbox.gear.guides import gear_how

        items = all_gear_items()
        counts = catalog_counts()
        self.assertGreaterEqual(counts["total"], 700)
        self.assertGreaterEqual(counts["weapon"], 180)
        self.assertGreaterEqual(counts["shield"], 50)
        self.assertGreaterEqual(counts["catalyst"], 20)
        self.assertGreaterEqual(counts["ring"], 100)
        self.assertGreaterEqual(
            counts["armor_head"] + counts["armor_body"] + counts["armor_arms"] + counts["armor_legs"],
            300,
        )
        missing = []
        for item in items:
            how_zh, how_en, how_ja = gear_how(item.item_id, item.category, item.name_en)
            if "按剧情推进拾取" in how_zh or how_zh.startswith("Obtain "):
                missing.append(item.name_zh or item.name_en)
            self.assertTrue(item.name_zh)
            self.assertTrue(item.name_en)
            self.assertTrue(item.name_ja)
            self.assertTrue(how_en)
            self.assertTrue(how_ja)
        self.assertEqual(missing, [])

    def test_morion_blade_comes_from_yuria_and_orbeck(self) -> None:
        from ds3_toolbox.gear.catalog import load_gear_catalog
        from ds3_toolbox.gear.guides import gear_how

        load_gear_catalog.cache_clear()
        how_zh, how_en, how_ja = gear_how(2180000, "weapon", "Morion Blade")
        self.assertIn("尤莉雅", how_zh)
        self.assertIn("欧贝克", how_zh)
        self.assertNotIn("监牢", how_zh)
        self.assertNotIn("地下监牢", how_zh)
        self.assertIn("Yuria", how_en)
        self.assertIn("Orbeck", how_en)
        self.assertNotIn("Dungeon", how_en)
        self.assertIn("ユリア", how_ja)
        self.assertIn("オーベック", how_ja)
        self.assertNotIn("地下牢", how_ja)

    def test_corrected_dlc_tags_and_known_locations(self) -> None:
        from ds3_toolbox.gear.catalog import all_gear_items, load_gear_catalog
        from ds3_toolbox.gear.guides import gear_how

        load_gear_catalog.cache_clear()
        by_id = {item.item_id: item for item in all_gear_items()}
        self.assertEqual(by_id[1140000].dlc, "dlc2")
        self.assertEqual(by_id[4090000].dlc, "")
        self.assertEqual(by_id[7150000].dlc, "")
        self.assertEqual(by_id[7180000].dlc, "dlc1")
        self.assertEqual(by_id[8310000].dlc, "dlc1")
        self.assertEqual(by_id[9250000].dlc, "dlc2")
        self.assertEqual(by_id[13410000].dlc, "dlc1")
        self.assertEqual(by_id[16140000].dlc, "dlc1")
        self.assertEqual(by_id[20310000].dlc, "dlc2")
        self.assertEqual(by_id[21300000].dlc, "dlc1")
        self.assertEqual(by_id[21310000].dlc, "dlc2")
        self.assertEqual(by_id[28501000].dlc, "dlc2")
        self.assertEqual(by_id[55500000].dlc, "dlc1")
        self.assertEqual(by_id[59500000].dlc, "")
        fallen_zh, _, _ = gear_how(19000000, "armor_head", "Fallen Knight Helm")
        self.assertIn("半路要塞", fallen_zh)
        court_zh, _, _ = gear_how(29000000, "armor_head", "Court Sorcerer Hood")
        self.assertIn("手怪", court_zh)
        murky_zh, _, _ = gear_how(1150000, "weapon", "Murky Hand Scythe")
        self.assertIn("玻璃", murky_zh)

    def test_acquisition_tags_cover_every_item(self) -> None:
        from ds3_toolbox.gear.catalog import all_gear_items, load_gear_catalog
        from ds3_toolbox.gear.tags import TAG_ORDER
        from ds3_toolbox.i18n import SUPPORTED_LOCALES, reset_for_tests, t
        from ds3_toolbox.ui.web_bridge import ToolboxController

        load_gear_catalog.cache_clear()
        items = all_gear_items()
        self.assertEqual(len(items), 764)
        by_id = {item.item_id: item for item in items}
        for item in items:
            self.assertTrue(item.tags, item.name_zh or item.name_en)
            self.assertTrue(set(item.tags).issubset(TAG_ORDER), item.tags)
        self.assertEqual(by_id[2180000].tags, ("quest",))
        self.assertEqual(by_id[3010000].tags, ("starting", "pickup", "quest"))
        self.assertEqual(by_id[5050000].tags, ("drop", "drop_guaranteed", "quest", "story"))
        self.assertEqual(by_id[6370000].tags, ("pickup",))
        self.assertEqual(by_id[2140000].tags, ("drop", "drop_guaranteed"))
        self.assertEqual(by_id[5010000].tags, ("shop",))
        self.assertEqual(by_id[21160000].tags, ("trade",))
        self.assertEqual(by_id[59500000].tags, ("unobtainable",))
        self.assertEqual(by_id[32000000].tags, ("story", "shop", "quest"))
        self.assertEqual(by_id[74000000].tags, ("story", "shop", "quest"))
        self.assertEqual(by_id[83000000].tags, ("shop",))
        self.assertEqual(by_id[53000000].tags, ("drop", "drop_guaranteed"))
        self.assertEqual(by_id[40000000].tags, ("drop", "drop_chance"))
        self.assertEqual(by_id[78500000].tags, ("pickup", "drop", "drop_chance"))
        drop_items = [item for item in items if "drop" in item.tags]
        self.assertTrue(drop_items)
        for item in drop_items:
            subtypes = [tag for tag in item.tags if tag in ("drop_chance", "drop_guaranteed")]
            self.assertEqual(len(subtypes), 1, item.name_zh or item.name_en)
        for item in items:
            if "drop" not in item.tags:
                self.assertNotIn("drop_chance", item.tags)
                self.assertNotIn("drop_guaranteed", item.tags)
        self.assertEqual(by_id[6270000].tags, ("transpose", "ng"))
        self.assertEqual(by_id[6270000].ng_cycle, 1)
        self.assertEqual(by_id[20000].tags, ("starting", "shop"))
        self.assertEqual(by_id[20000].ng_cycle, 0)
        self.assertEqual(by_id[20001].ng_cycle, 1)
        self.assertIn("ng", by_id[20001].tags)
        self.assertEqual(by_id[20002].ng_cycle, 1)
        self.assertIn("ng", by_id[20002].tags)
        self.assertEqual(by_id[20003].ng_cycle, 2)
        self.assertIn("ng", by_id[20003].tags)
        self.assertEqual(by_id[20012].ng_cycle, 2)
        self.assertIn("ng", by_id[20012].tags)
        self.assertEqual(by_id[20013].ng_cycle, 0)
        self.assertNotIn("ng", by_id[20013].tags)
        self.assertEqual(by_id[20430].ng_cycle, 0)
        self.assertNotIn("ng", by_id[20430].tags)
        self.assertEqual(by_id[5040000].tags, ("covenant",))
        self.assertEqual(by_id[20210].tags, ("pickup", "shop"))
        self.assertEqual(by_id[16070000].tags, ("story",))

        for locale_code in SUPPORTED_LOCALES:
            reset_for_tests(locale_code=locale_code)
            for tag in TAG_ORDER:
                label = t(f"gear.tag_{tag}")
                self.assertTrue(label)
                self.assertNotEqual(label, f"gear.tag_{tag}")
            self.assertTrue(t("gear.tag_all"))
            self.assertTrue(t("gear.tag_drop_chance"))
            self.assertTrue(t("gear.tag_drop_guaranteed"))

        reset_for_tests(locale_code="zh-CN")
        payload = ToolboxController(initial_tab="gear").get_state()
        gear_items = payload["gear"]["items"]
        self.assertEqual(len(gear_items), 764)
        morion = next(item for item in gear_items if item["item_id"] == 2180000)
        self.assertEqual(morion["tags"], ["quest"])
        self.assertEqual(morion["tag_labels"], ["支线任务"])
        irithyll = next(item for item in gear_items if item["item_id"] == 2140000)
        self.assertEqual(irithyll["tags"], ["drop", "drop_guaranteed"])
        self.assertEqual(irithyll["tag_labels"], ["必定掉落"])
        soldier = next(item for item in gear_items if item["item_id"] == 40000000)
        self.assertEqual(soldier["tag_labels"], ["概率掉落"])
        from pathlib import Path

        html_gear = (Path(__file__).resolve().parents[1] / "ds3_toolbox" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-filter="drop"', html_gear)
        self.assertIn('id="gear-drop-pills"', html_gear)
        self.assertIn('data-filter="drop_chance"', html_gear)
        self.assertIn('data-filter="drop_guaranteed"', html_gear)
        life_plus = next(item for item in gear_items if item["item_id"] == 20001)
        self.assertIn("ng", life_plus["tags"])
        self.assertIn("二周目", life_plus["tag_labels"])
        life_plus3 = next(item for item in gear_items if item["item_id"] == 20003)
        self.assertIn("三周目", life_plus3["tag_labels"])
        reset_for_tests(preference="system")

    def test_live_save_detects_owned_gear(self) -> None:
        from ds3_toolbox.gear.inventory import collect_owned_gear
        from ds3_toolbox.gear.tracker import build_gear_report
        from ds3_toolbox.guide.save import find_save_files, load_save

        saves = find_save_files()
        if not saves:
            self.skipTest("本机没有黑暗之魂 3 存档")
        save = load_save(saves[0])
        slot = next((s for s in save.slots if s.occupied and s.raw), None)
        if slot is None:
            self.skipTest("存档中没有可解析角色")
        owned = collect_owned_gear(slot.raw)
        self.assertIsNotNone(owned)
        weapons, armor, rings = owned
        self.assertTrue(weapons or armor or rings)
        report = build_gear_report(save_path=saves[0], slot_index=slot.index)
        self.assertTrue(report.scan_ok)
        self.assertGreater(report.total_count, 700)
        self.assertGreater(report.owned_count, 0)
        self.assertEqual(report.owned_count + sum(1 for item in report.items if not item.owned), report.total_count)

    def test_weapon_upgrade_ids_normalize_to_base(self) -> None:
        from ds3_toolbox.gear.inventory import weapon_base_id

        self.assertEqual(weapon_base_id(2010000), 2010000)
        self.assertEqual(weapon_base_id(2010010), 2010000)
        self.assertEqual(weapon_base_id(2011300), 2010000)


class KeyItemCollectionTests(unittest.TestCase):
    def test_catalog_covers_shards_ashes_and_guides(self) -> None:
        from ds3_toolbox.keyitems.catalog import all_key_items, catalog_counts, load_key_catalog
        from ds3_toolbox.keyitems.defs import guide_for
        from ds3_toolbox.keyitems.icons import bundled_key_icons_ready

        load_key_catalog.cache_clear()
        items = all_key_items()
        counts = catalog_counts()
        self.assertGreaterEqual(len(items), 60)
        self.assertEqual(counts["flask"], 2)
        self.assertGreaterEqual(counts["ash"], 18)
        by_id = {item.item_id: item for item in items}
        self.assertEqual(by_id[2141].total, 11)
        self.assertEqual(by_id[2143].total, 10)
        self.assertEqual(len(by_id[2141].flags), 11)
        self.assertEqual(len(by_id[2143].flags), 10)
        self.assertIn(2015, by_id[2013].extra_ids)
        self.assertNotIn(2011, by_id)
        self.assertNotIn(2121, by_id)
        self.assertIn(54000320, by_id[2149].flags)
        self.assertIn(70000107, by_id[2149].flags)
        self.assertIn("无火祭祀场", by_id[2149].how_zh)
        for item in items:
            how_zh, how_en, how_ja = guide_for(item.item_id)
            self.assertTrue(item.name_zh and item.name_en and item.name_ja)
            self.assertTrue(how_zh and how_en and how_ja)
            self.assertTrue(item.flags)
        self.assertTrue(bundled_key_icons_ready())

    def test_flag_reader_maps_pickup_and_shop_flags(self) -> None:
        from ds3_toolbox.guide.flags import flag_offset

        self.assertIsNotNone(flag_offset(53000000))
        self.assertIsNotNone(flag_offset(50002100))
        self.assertIsNotNone(flag_offset(50006121))
        self.assertIsNotNone(flag_offset(74001020))
        self.assertIsNotNone(flag_offset(74001094))
        self.assertIsNotNone(flag_offset(6831))
        self.assertIsNotNone(flag_offset(70000100))
        self.assertIsNotNone(flag_offset(70000107))
        self.assertIsNotNone(flag_offset(70000121))

    def test_bridge_exposes_key_item_page(self) -> None:
        from ds3_toolbox.i18n import reset_for_tests
        from ds3_toolbox.ui.web_bridge import ToolboxController

        reset_for_tests(preference="zh-CN")
        payload = ToolboxController(initial_tab="keys").get_state()
        items = payload["keys"]["items"]
        self.assertEqual(len(items), payload["keys"]["total_count"])
        estus = next(item for item in items if item["item_id"] == 2141)
        self.assertEqual(estus["total"], 11)
        self.assertTrue(estus["name"])
        html = (Path(__file__).resolve().parents[1] / "ds3_toolbox" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-nav="keys"', html)
        self.assertIn('id="page-keys"', html)
        reset_for_tests(preference="system")

    def test_live_save_detects_consumed_key_items(self) -> None:
        from ds3_toolbox.guide.save import find_save_files, load_save
        from ds3_toolbox.keyitems.inventory import scan_owned_goods
        from ds3_toolbox.keyitems.tracker import build_key_report

        saves = find_save_files()
        if not saves:
            self.skipTest("本机没有黑暗之魂 3 存档")
        save = load_save(saves[0])
        slot = next((s for s in save.slots if s.occupied and s.raw), None)
        if slot is None:
            self.skipTest("存档中没有可解析角色")
        owned = scan_owned_goods(slot.raw)
        self.assertIsNotNone(owned)
        report = build_key_report(save_path=saves[0], slot_index=slot.index)
        self.assertTrue(report.scan_ok)
        self.assertGreater(report.total_count, 50)
        by_id = {status.item.item_id: status for status in report.items}
        if slot.name == "oldmoon":
            self.assertEqual(by_id[2141].collected, 11)
            self.assertEqual(by_id[2143].collected, 10)
            self.assertTrue(by_id[2141].owned)
            self.assertTrue(by_id[2143].owned)
            self.assertTrue(by_id[2103].owned)
            self.assertTrue(by_id[2009].owned)
            self.assertTrue(by_id[2013].owned)
            self.assertTrue(by_id[2107].owned)
            self.assertTrue(by_id[2116].owned)
            self.assertFalse(by_id[2149].owned)
            self.assertEqual(owned.get(2141, 0), 0)
            from ds3_toolbox.guide.flags import find_flag_blob, read_event_flag

            blob = find_flag_blob(slot.raw)
            self.assertTrue(read_event_flag(slot.raw, 70000100, blob))
            self.assertTrue(read_event_flag(slot.raw, 70000116, blob))
            self.assertFalse(read_event_flag(slot.raw, 70000107, blob))
            self.assertFalse(read_event_flag(slot.raw, 54000320, blob))


class DropRuntimeStatusTests(unittest.TestCase):
    def test_runtime_status_reports_live_game_and_file_kind(self) -> None:
        from ds3_toolbox.ui.web_bridge import ToolboxController
        from ds3_toolbox.ui.win32_overlay import is_ds3_running

        controller = ToolboxController(initial_tab="drop")
        payload = controller.get_state()
        self.assertIn("backup", payload["drop"])
        self.assertIn(payload["drop"]["backup"]["kind"], {"vanilla", "modified", "modified_no_backup", "unknown", "missing"})
        live = controller.refresh_runtime_status(controller.data0_path)
        self.assertTrue(live["ok"])
        self.assertEqual(live["overlay"]["game_running"], is_ds3_running())
        self.assertEqual(live["drop"]["backup"]["kind"], payload["drop"]["backup"]["kind"])

    def test_game_running_follows_process_not_stale_window_cache(self) -> None:
        from unittest.mock import patch

        from ds3_toolbox.ui.win32_overlay import describe_ds3_overlay_setup

        with patch("ds3_toolbox.ui.win32_overlay.find_ds3_window", return_value=None):
            with patch("ds3_toolbox.ui.win32_overlay.is_ds3_process_running", return_value=False):
                self.assertFalse(describe_ds3_overlay_setup()["game_running"])
            with patch("ds3_toolbox.ui.win32_overlay.is_ds3_process_running", return_value=True):
                self.assertTrue(describe_ds3_overlay_setup()["game_running"])

    def test_overlay_reads_windowed_or_fullscreen_from_config_when_game_closed(self) -> None:
        from unittest.mock import patch

        from ds3_toolbox.i18n import reset_for_tests
        from ds3_toolbox.ui.win32_overlay import describe_ds3_overlay_setup

        reset_for_tests(locale_code="zh-CN")
        windowed_cfg = {
            "screen_mode": "WINDOW",
            "win_w": 1920,
            "win_h": 1080,
            "full_w": 1920,
            "full_h": 1080,
        }
        fullscreen_cfg = {
            "screen_mode": "FULLSCREEN",
            "win_w": 1280,
            "win_h": 720,
            "full_w": 1920,
            "full_h": 1080,
        }
        with patch("ds3_toolbox.ui.win32_overlay.find_ds3_window", return_value=None):
            with patch("ds3_toolbox.ui.win32_overlay.is_ds3_process_running", return_value=False):
                with patch("ds3_toolbox.ui.win32_overlay.read_graphics_config", return_value=windowed_cfg):
                    info = describe_ds3_overlay_setup()
                    self.assertEqual(info["status"], "not_running")
                    self.assertEqual(info["config_screen_mode"], "WINDOW")
                    self.assertTrue(info["already_windowed_cfg"])
                    self.assertIn("窗口模式", str(info["status_short"]))
                    self.assertIn("1920×1080", str(info["status_short"]))
                    self.assertEqual(info["next_hint"], "")
                    self.assertFalse(info["show_windowed_btn"])
                with patch("ds3_toolbox.ui.win32_overlay.read_graphics_config", return_value=fullscreen_cfg):
                    info = describe_ds3_overlay_setup()
                    self.assertEqual(info["config_screen_mode"], "FULLSCREEN")
                    self.assertFalse(info["already_windowed_cfg"])
                    self.assertIn("全屏", str(info["status_short"]))
                    self.assertIn("1920×1080", str(info["status_short"]))
                    self.assertTrue(info["show_windowed_btn"])
                    self.assertNotIn("直接打开游戏", str(info["next_hint"]))


if __name__ == "__main__":
    unittest.main()
