"""Tests for locale detection, catalogs, and localized UI payloads."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from ds3_toolbox.drop.item_lot import COVENANT_ITEMS
from ds3_toolbox.guide.catalog import ACHIEVEMENTS, COLLECTIBLES_BY_CATEGORY, SORCERIES
from ds3_toolbox.guide.catalog_i18n import ACHIEVEMENT_I18N, COLLECTIBLE_I18N
from ds3_toolbox.guide.localize import achievement_name, collectible_how, collectible_name, covenant_item_name
from ds3_toolbox.guide.tracker import build_report, format_report_text
from ds3_toolbox.i18n import (
    DEFAULT_LOCALE,
    SUPPORTED_LOCALES,
    detect_system_locale,
    normalize_locale,
    prefs_path,
    reset_for_tests,
    resolve_locale,
    set_preference,
    t,
)
from ds3_toolbox.ui.web_bridge import ToolboxController


class LocaleDetectionTests(unittest.TestCase):
    def test_normalize_maps_supported_families(self) -> None:
        self.assertEqual(normalize_locale("zh-CN"), "zh-CN")
        self.assertEqual(normalize_locale("zh_TW"), "zh-CN")
        self.assertEqual(normalize_locale("ja-JP"), "ja")
        self.assertEqual(normalize_locale("en_US"), "en")
        self.assertEqual(normalize_locale("system"), "system")
        self.assertIsNone(normalize_locale("ko-KR"))
        self.assertIsNone(normalize_locale("fr"))

    def test_unsupported_preference_falls_back_to_system_or_english(self) -> None:
        self.assertIn(detect_system_locale(), SUPPORTED_LOCALES)
        self.assertEqual(resolve_locale("en"), "en")
        self.assertEqual(resolve_locale("ja"), "ja")
        self.assertEqual(resolve_locale("zh-CN"), "zh-CN")
        self.assertIn(resolve_locale("ko"), SUPPORTED_LOCALES)
        self.assertEqual(DEFAULT_LOCALE, "en")

    def test_explicit_preference_overrides_system(self) -> None:
        self.assertEqual(set_preference("ja", persist=False), "ja")
        self.assertEqual(t("nav.home"), "ホーム")
        self.assertEqual(set_preference("en", persist=False), "en")
        self.assertEqual(t("nav.home"), "Home")
        self.assertEqual(set_preference("zh-CN", persist=False), "zh-CN")
        self.assertEqual(t("nav.home"), "首页")


class CatalogLocalizationTests(unittest.TestCase):
    def test_collectibles_and_achievements_have_en_ja_fields(self) -> None:
        items = [item for group in COLLECTIBLES_BY_CATEGORY.values() for item in group]
        self.assertGreaterEqual(len(items), 200)
        for item in items:
            extra = COLLECTIBLE_I18N.get(item.item_id, {})
            self.assertTrue(extra.get("name_ja"), f"missing name_ja for {item.item_id:#x}")
            self.assertTrue(extra.get("how_en"), f"missing how_en for {item.item_id:#x}")
            self.assertTrue(extra.get("how_ja"), f"missing how_ja for {item.item_id:#x}")
        self.assertEqual(len(ACHIEVEMENT_I18N), 43)
        for ach in ACHIEVEMENTS:
            extra = ACHIEVEMENT_I18N[ach.ach_id]
            self.assertTrue(extra.get("name_ja"), ach.ach_id)
            self.assertTrue(extra.get("desc_en"), ach.ach_id)
            self.assertTrue(extra.get("desc_ja"), ach.ach_id)
            self.assertTrue(extra.get("guide_en"), ach.ach_id)
            self.assertTrue(extra.get("guide_ja"), ach.ach_id)

    def test_collectible_and_achievement_names_follow_locale(self) -> None:
        soul_arrow = SORCERIES[0]
        reset_for_tests(locale_code="zh-CN")
        self.assertEqual(collectible_name(soul_arrow), "灵魂箭")
        reset_for_tests(locale_code="en")
        self.assertEqual(collectible_name(soul_arrow), "Soul Arrow")
        self.assertIn("Sorcerer", collectible_how(soul_arrow))
        reset_for_tests(locale_code="ja")
        self.assertEqual(collectible_name(soul_arrow), "ソウルの矢")

        dark_soul = next(item for item in ACHIEVEMENTS if item.ach_id == "ACH00")
        reset_for_tests(locale_code="en")
        self.assertEqual(achievement_name(dark_soul), "The Dark Soul")
        reset_for_tests(locale_code="ja")
        self.assertEqual(achievement_name(dark_soul), "ダークソウル")

        concord = next(item for item in COVENANT_ITEMS if item.key == "concord")
        reset_for_tests(locale_code="en")
        self.assertEqual(covenant_item_name(concord), "Proof of a Concord Kept")
        reset_for_tests(locale_code="ja")
        self.assertEqual(covenant_item_name(concord), "約定の証")


class LocalizedOutputTests(unittest.TestCase):
    def test_cli_report_title_follows_locale(self) -> None:
        report = build_report()
        reset_for_tests(locale_code="en")
        self.assertIn("Achievement Guide - Dark Souls III", format_report_text(report, only_missing=True))
        reset_for_tests(locale_code="ja")
        self.assertIn("全実績ガイドツール-ダークソウル3", format_report_text(report, only_missing=True))

    def test_web_payload_contains_i18n_bundle_and_localized_names(self) -> None:
        prefs = prefs_path()
        original = prefs.read_text(encoding="utf-8") if prefs.is_file() else None
        try:
            reset_for_tests(preference="en", locale_code="en")
            controller = ToolboxController(initial_tab="overview")
            payload = controller.get_state()
            self.assertEqual(payload["i18n"]["locale"], "en")
            self.assertEqual(payload["i18n"]["strings"]["nav.home"], "Home")
            self.assertTrue(payload["achievements"])
            self.assertEqual(payload["covenants"][0]["name"], "Proof of a Concord Kept")

            switched = controller.set_locale("ja")
            self.assertTrue(switched["ok"])
            self.assertEqual(switched["i18n"]["locale"], "ja")
            self.assertEqual(switched["i18n"]["strings"]["nav.about"], "情報")
            self.assertEqual(switched["covenants"][0]["name"], "約定の証")
        finally:
            if original is None:
                if prefs.is_file():
                    prefs.unlink()
            else:
                prefs.write_text(original, encoding="utf-8")
            reset_for_tests(preference="system")

    def test_locale_files_are_valid_json(self) -> None:
        locale_dir = Path(__file__).resolve().parents[1] / "ds3_toolbox" / "locales"
        for code in SUPPORTED_LOCALES:
            data = json.loads((locale_dir / f"{code}.json").read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
            self.assertGreater(len(data), 700)


if __name__ == "__main__":
    unittest.main()
