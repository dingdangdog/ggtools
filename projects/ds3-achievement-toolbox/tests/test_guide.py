"""Tests for the read-only achievement guide core in ds3_toolbox."""

from __future__ import annotations

import struct
import unittest

from ds3_toolbox.cli import _wants_cli
from ds3_toolbox.i18n import reset_for_tests
from ds3_toolbox.guide.catalog import (
    ACHIEVEMENTS,
    GESTURES,
    MIRACLES,
    PYROMANCIES,
    RINGS,
    SORCERIES,
    catalog_counts,
)
from ds3_toolbox.guide.crypto import DS3_SAVE_KEY, aes128_cbc_decrypt, aes128_cbc_decrypt_pure
from ds3_toolbox.guide.save import (
    EVENT_FLAG_BLOB_DELTA,
    EVENT_FLAG_SECTION_DELTA,
    GESTURE_ENTRY_COUNT,
    GESTURE_TABLE_BYTES,
    _read_playthrough_info,
    collect_owned_gestures,
    collect_owned_ids,
    find_gesture_table_offset,
    find_save_files,
    inventory_encode,
    load_save,
    read_common_event_flag,
)
from ds3_toolbox.guide.steam import find_steam_root, load_steam_achievements
from ds3_toolbox.guide.tracker import build_report, format_report_text
from ds3_toolbox.ui.win32_overlay import rgb_to_colorref


class CatalogTests(unittest.TestCase):
    def test_required_counts(self) -> None:
        counts = catalog_counts()
        self.assertEqual(counts["achievement"], 43)
        self.assertEqual(counts["sorcery"], 34)
        self.assertEqual(counts["pyromancy"], 27)
        self.assertEqual(counts["miracle"], 35)
        self.assertEqual(counts["ring"], 107)
        self.assertEqual(counts["gesture"], 33)
        self.assertEqual(len({item.item_id for item in RINGS}), 107)
        self.assertEqual(len({item.ach_id for item in ACHIEVEMENTS}), 43)
        self.assertEqual(len(SORCERIES), 34)
        self.assertEqual(len(PYROMANCIES), 27)
        self.assertEqual(len(MIRACLES), 35)
        self.assertEqual(len(GESTURES), 33)
        self.assertTrue(any(item.name_zh == "钢铁庇佑戒指" for item in RINGS))
        self.assertTrue(any("离群恶魔" in item.how_zh for item in PYROMANCIES))

    def test_dlc_rings_are_excluded(self) -> None:
        ids = {item.item_id for item in RINGS}
        self.assertNotIn(0x20005208, ids)  # Chillbite
        self.assertNotIn(0x20004E2D, ids)  # Chloranthy +3
        self.assertIn(0x20004E23, ids)  # Life Ring +3 counts

    def test_gesture_slots_are_complete_and_aligned(self) -> None:
        slots = [item.gesture_slot for item in GESTURES]
        self.assertEqual(slots, list(range(33)))
        by_slot = {item.gesture_slot: item for item in GESTURES}
        self.assertEqual(by_slot[0].name_en, "Point Forward")
        self.assertEqual(by_slot[5].name_en, "Call Over")
        self.assertEqual(by_slot[13].name_en, "Praise the Sun")
        self.assertEqual(by_slot[16].name_en, "Proper Bow")
        self.assertEqual(by_slot[32].name_en, "Path of the Dragon")


class CryptoTests(unittest.TestCase):
    def test_pure_python_roundtrip_matches_block_size(self) -> None:
        iv = bytes(range(16))
        cipher = bytes(range(32))
        plain = aes128_cbc_decrypt_pure(DS3_SAVE_KEY, iv, cipher)
        self.assertEqual(len(plain), 32)
        native = aes128_cbc_decrypt(DS3_SAVE_KEY, iv, cipher)
        self.assertEqual(plain, native)


class InventoryEncodeTests(unittest.TestCase):
    def test_spell_and_ring_encoding(self) -> None:
        self.assertEqual(inventory_encode(0x4013D620), 0xB013D620)
        self.assertEqual(inventory_encode(0x20004E20), 0xA0004E20)

    def test_scan_finds_encoded_ids(self) -> None:
        blob = b"\x00" * 16 + struct.pack("<I", 0xB013D620) + struct.pack("<I", 0xA0004E20)
        owned = collect_owned_ids(blob, [0x4013D620, 0x20004E20, 0x40282170])
        self.assertEqual(owned, {0x4013D620, 0x20004E20})


class GestureTableTests(unittest.TestCase):
    @staticmethod
    def _build_gesture_table(unlocked_slots: set[int]) -> bytes:
        buf = bytearray()
        for i in range(GESTURE_ENTRY_COUNT):
            bit = 1 if i in unlocked_slots else 0
            val = ((i + 1) << 1) | bit
            buf.extend(struct.pack("<HH", val, i))
        return bytes(buf)

    def test_collect_owned_gestures_from_valid_table(self) -> None:
        unlocked = set(range(33)) - {5, 16}
        table = self._build_gesture_table(unlocked)
        blob = b"\xAA" * 64 + table + b"\x00" * 128
        self.assertEqual(find_gesture_table_offset(blob), 64)
        self.assertEqual(collect_owned_gestures(blob), unlocked)

    def test_collect_owned_gestures_rejects_noise(self) -> None:
        blob = b"\x03\x00\x00\x00" + b"\x00" * 512
        self.assertIsNone(find_gesture_table_offset(blob))
        self.assertIsNone(collect_owned_gestures(blob))

    def test_playthrough_cycle_distinguishes_cleared_ng_from_ng_plus(self) -> None:
        def _make_buf(clear_count: int, active_flags: list[int]) -> bytes:
            table = self._build_gesture_table(set(range(7)))
            prefix = bytearray(table + struct.pack("<I", 0) + b"\x00" * 0x92)
            clear_off = len(prefix)
            prefix.extend(struct.pack("<H", clear_count))
            blob_off = clear_off + EVENT_FLAG_SECTION_DELTA + EVENT_FLAG_BLOB_DELTA
            prefix.extend(b"\x00" * (blob_off + 64 - len(prefix)))
            for fid in active_flags:
                byte_off = blob_off + (fid // 32) * 4 + 3 - ((fid % 32) // 8)
                bit = 7 - (fid % 8)
                prefix[byte_off] |= 1 << bit
            return bytes(prefix)

        buf_ng_cleared = _make_buf(clear_count=1, active_flags=[50])
        self.assertEqual(_read_playthrough_info(buf_ng_cleared, 0), (0, True))
        buf_ng_plus = _make_buf(clear_count=1, active_flags=[50, 51])
        self.assertEqual(_read_playthrough_info(buf_ng_plus, 0), (1, False))
        blob_off = GESTURE_TABLE_BYTES + 4 + 0x92 + EVENT_FLAG_SECTION_DELTA + EVENT_FLAG_BLOB_DELTA
        self.assertTrue(read_common_event_flag(buf_ng_cleared, blob_off, 50))
        self.assertFalse(read_common_event_flag(buf_ng_cleared, blob_off, 51))


class Win32HelperTests(unittest.TestCase):
    def test_rgb_to_colorref(self) -> None:
        self.assertEqual(rgb_to_colorref("#5c4727"), 0x0027475C)


class GuideCliModeTests(unittest.TestCase):
    def test_dump_and_help_use_cli_stdio(self) -> None:
        self.assertTrue(_wants_cli(["--dump"]))
        self.assertTrue(_wants_cli(["--dump-keys"]))
        self.assertTrue(_wants_cli(["--help"]))
        self.assertTrue(_wants_cli(["--save", "DS30000.sl2"]))
        self.assertFalse(_wants_cli([]))
        self.assertFalse(_wants_cli(["--mini"]))
        self.assertFalse(_wants_cli(["--tab", "drop"]))


class LiveMachineTests(unittest.TestCase):
    def test_real_save_if_present(self) -> None:
        saves = find_save_files()
        if not saves:
            self.skipTest("本机没有黑暗之魂 3 存档")
        save = load_save(saves[0], [item.item_id for item in SORCERIES + RINGS + MIRACLES + PYROMANCIES])
        occupied = save.occupied_slots
        self.assertTrue(occupied, "存档中应至少有一个角色")
        character = occupied[0]
        self.assertTrue(character.name)
        self.assertGreater(character.level, 0)
        self.assertTrue(character.owned_ids)
        self.assertTrue(character.gestures_available)
        self.assertGreaterEqual(len(character.owned_gestures), 7)
        self.assertLessEqual(len(character.owned_gestures), 33)

    def test_steam_achievements_if_present(self) -> None:
        if find_steam_root() is None:
            self.skipTest("本机没有 Steam")
        try:
            items = load_steam_achievements()
        except Exception as exc:  # pragma: no cover
            self.skipTest(str(exc))
        self.assertEqual(len(items), 43)
        self.assertTrue(any(item.name_zh for item in items))
        self.assertTrue(all(item.icon.endswith(".jpg") for item in items))
        self.assertTrue(all(item.icon_gray.endswith(".jpg") for item in items))

    def test_report_builds(self) -> None:
        reset_for_tests(locale_code="zh-CN")
        report = build_report()
        self.assertEqual(report.total_count, 43)
        self.assertEqual(len(report.achievements), 43)
        text = format_report_text(report, only_missing=True)
        self.assertIn("全成就指引工具-黑暗之魂3", text)
        bonfire = next(item for item in report.achievements if item.definition.ach_id == "ACH15")
        estus = next(item for item in report.achievements if item.definition.ach_id == "ACH16")
        gestures = next(item for item in report.achievements if item.definition.ach_id == "ACH14")
        self.assertEqual(bonfire.total_count, 1)
        self.assertEqual(estus.total_count, 1)
        self.assertEqual(gestures.total_count, 33)
        if report.character and report.character.gestures_available:
            self.assertEqual(gestures.owned_count, len(report.character.owned_gestures))
            self.assertEqual(len(gestures.missing), 33 - gestures.owned_count)
        if bonfire.unlocked:
            self.assertEqual(bonfire.missing, [])
        if estus.unlocked:
            self.assertEqual(estus.missing, [])


if __name__ == "__main__":
    unittest.main()
