"""Integration tests for DS3 Achievement Toolbox linkage and UI smoke validation."""

from __future__ import annotations

import unittest

from ds3_toolbox.covenant_link import (
    COVENANT_REWARD_LINKS,
    analyze_covenant_needs,
    is_covenant_related_achievement,
    link_for_item,
    recommended_covenant_keys,
)
from ds3_toolbox.drop.game_icons import FALLBACK_ICON, game_dir_from_data0, load_covenant_icon_sources
from ds3_toolbox.drop.item_lot import COVENANT_BY_KEY, COVENANT_ITEMS
from ds3_toolbox.drop.locate import find_ds3_data0_candidates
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
            app.switch_mode("drawer")
            app.root.update_idletasks()
            self.assertEqual(app.mode, "drawer")
        finally:
            app._quit()


class WebBridgeTests(unittest.TestCase):
    def test_web_assets_and_controller_payload(self) -> None:
        from ds3_toolbox.paths import web_ui_dir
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
        ):
            self.assertTrue((web_dir / rel).is_file(), f"Missing web UI asset: {rel}")

        controller = ToolboxController(initial_tab="overview")
        payload = controller.get_state()
        self.assertEqual(payload["stats"]["total"], 43)
        self.assertEqual(len(payload["achievements"]), 43)
        self.assertEqual(len(payload["collectible_chips"]), 5)
        self.assertEqual(len(payload["covenants"]), 7)

        # Every achievement maps to an existing bundled icon
        for ach in payload["achievements"]:
            self.assertTrue((web_dir / ach["icon"]).is_file(), f"Missing icon for {ach['ach_id']}")
        self.assertEqual(icon_for_achievement("ACH00", None), "assets/icon_ring.webp")
        self.assertEqual(icon_for_achievement("ACH41", None), "assets/icon_bonfire.webp")

        # Pin / unpin & prefs toggles work cleanly
        st = controller.toggle_pin("ACH13")
        self.assertEqual(st["explicit_pinned_id"], "ACH13")
        st = controller.toggle_pin("ACH13")
        self.assertIsNone(st["explicit_pinned_id"])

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
            if icon.startswith("data:image/png;base64,"):
                self.assertGreater(len(icon), 64)
            else:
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
        self.assertIn("把游戏设为窗口模式", html_overlay)
        self.assertIn("铺满屏幕", html_overlay)
        self.assertIn("游戏内浮窗效果预览", html_overlay)
        self.assertIn("浮窗快捷操作", html_overlay)
        self.assertIn("assets/hero_banner.webp", html_overlay)
        self.assertNotIn("overlay_preview.png", html_overlay)
        self.assertNotIn("写入本机分辨率窗口配置", html_overlay)
        self.assertIn('id="tool-panel-hub"', html_overlay)
        self.assertIn("游戏内浮窗工具", html_overlay)
        self.assertIn("道具掉落率修改", html_overlay)
        self.assertIn("存档备份与恢复", html_overlay)
        self.assertIn("tbx-card-title-line", html_overlay)
        self.assertIn("返回工具箱", html_overlay)
        self.assertNotIn("按缺口勾选", html_overlay)
        self.assertNotIn("drop-link-summary", html_overlay)
        self.assertNotIn('id="settings-panel-save"', html_overlay)
        self.assertNotIn('id="drop-filter-tabs"', html_overlay)
        self.assertNotIn('id="drop-detail-route"', html_overlay)
        self.assertNotIn("掉落位置", html_overlay)
        self.assertIn("勾选要改掉率的道具", html_overlay)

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
    def test_missing_game_dir_falls_back_to_bundled_icon(self) -> None:
        sources = load_covenant_icon_sources(None)
        self.assertEqual(len(sources), len(COVENANT_ITEMS))
        for item in COVENANT_ITEMS:
            self.assertEqual(sources[item.key], FALLBACK_ICON)

    def test_extracts_original_icons_from_local_game_when_present(self) -> None:
        candidates = find_ds3_data0_candidates()
        game_dir = game_dir_from_data0(candidates[0]) if candidates else None
        if game_dir is None:
            self.skipTest("本机未找到黑暗之魂 3 游戏目录")
        sources = load_covenant_icon_sources(game_dir)
        extracted = [src for src in sources.values() if src.startswith("data:image/png;base64,")]
        self.assertEqual(len(extracted), len(COVENANT_ITEMS))


class SaveBackupManagerTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
