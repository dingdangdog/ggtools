"""Comprehensive unit & end-to-end tests for DS3 Guaranteed Item Drop Mod."""

from __future__ import annotations

import os
from pathlib import Path
import struct
import tempfile
import unittest

from ds3_drop_mod.bnd4 import BND4Archive
from ds3_drop_mod.cli import (
    _wants_cli,
    install_patched_data0,
    main as cli_main,
    restore_original_data0,
    sha256_file,
)
from ds3_drop_mod.paths import app_root, output_dir
from ds3_drop_mod.service import generate_mod, inspect_data0
from ds3_drop_mod.crypto import (
    DS3_REGULATION_KEY,
    aes256_cbc_decrypt_pure,
    aes256_cbc_decrypt_raw,
    aes256_cbc_encrypt_pure,
    aes256_cbc_encrypt_raw,
    decrypt_ds3_regulation,
    detect_padding_mode,
    encrypt_ds3_regulation,
)
from ds3_drop_mod.dcx import build_ds3_dcx, decompress_dcx
from ds3_drop_mod.item_lot import (
    CAT_GOODS,
    CAT_NONE,
    CAT_PROTECTOR,
    CAT_WEAPON,
    ItemLotError,
    ItemLotRowData,
    format_patch_report,
    inspect_regulation_bytes,
    patch_regulation_bytes,
)
from ds3_drop_mod.param import ParamFile


def _make_itemlot_row(
    row_id: int,
    slots: list[tuple[int, int, int, int, int, int]],
    get_item_flag_id: int = -1,
    tail: bytes = b"\xFF\x00\x00\x00",  # DS3 152-byte row (ClearCount=-1 + 3 pad bytes)
) -> tuple[int, bytes]:
    """Build a single DS3 ItemLotParam row.

    Each tuple in `slots`: (item_id, category, base_point, cumulate_point, slot_flag, qty)
    """
    item_ids = [0] * 8
    cats = [CAT_NONE] * 8
    base_pts = [0] * 8
    cum_pts = [0] * 8
    slot_flags = [-1] * 8
    qtys = [0] * 8

    for idx, (iid, cat, bp, cp, sf, qty) in enumerate(slots):
        item_ids[idx] = iid
        cats[idx] = cat
        base_pts[idx] = bp
        cum_pts[idx] = cp
        slot_flags[idx] = sf
        qtys[idx] = qty

    row = ItemLotRowData(
        row_id=row_id,
        raw_tail=tail,
        item_ids=item_ids,
        categories=cats,
        base_points=base_pts,
        cumulate_points=cum_pts,
        slot_flags=slot_flags,
        get_item_flag_id=get_item_flag_id,
        cumulate_num_flag_id=-1,
        cumulate_num_max=0,
        rarity=0,
        item_nums=qtys,
        enable_luck_bits=0xFF,
        cumulate_reset_bits=0,
    )
    return row_id, row.encode("<")


def _build_ds3_param(param_type: str, rows: list[tuple[int, bytes]]) -> bytes:
    """Build a DS3 64-bit LongDataOffset PARAM binary file (format2D=0x07)."""
    header_size = 0x40
    row_headers_size = len(rows) * 24
    data_start = header_size + row_headers_size
    data_blob = bytearray()
    row_offsets: list[int] = []
    for _, raw in rows:
        row_offsets.append(data_start + len(data_blob))
        data_blob.extend(raw)
    strings_offset = data_start + len(data_blob)
    strings_blob = b"\x00\x00"  # empty string table

    hdr = bytearray(header_size)
    struct.pack_into("<I", hdr, 0x00, strings_offset)
    struct.pack_into("<H", hdr, 0x04, 0)
    struct.pack_into("<h", hdr, 0x06, 0)
    struct.pack_into("<h", hdr, 0x08, 3)  # paramdefDataVersion
    struct.pack_into("<H", hdr, 0x0A, len(rows))
    pt_bytes = param_type.encode("ascii")[:32]
    hdr[0x0C : 0x0C + len(pt_bytes)] = pt_bytes
    hdr[0x2C] = 0x00  # little endian
    hdr[0x2D] = 0x07  # Flag01 | IntDataOffset | LongDataOffset (DS3)
    hdr[0x2E] = 0x01  # UnicodeRowNames
    hdr[0x2F] = 0x03  # paramdefFormatVersion
    struct.pack_into("<q", hdr, 0x30, data_start)
    struct.pack_into("<q", hdr, 0x38, 0)

    row_table = bytearray()
    for (row_id, _), off in zip(rows, row_offsets):
        row_table.extend(struct.pack("<iiqq", row_id, 0, off, strings_offset))

    return bytes(hdr) + bytes(row_table) + bytes(data_blob) + strings_blob


def _build_ds3_bnd4(files: list[tuple[int, str, bytes]]) -> bytes:
    """Build a DS3-format BND4 archive (format=0x74 -> rev 0x2E, entrySize=0x24, UTF-16LE)."""
    header_size = 0x40
    entry_size = 0x24
    entries_end = header_size + len(files) * entry_size

    # UTF-16LE null-terminated names immediately follow entry headers
    name_offsets: list[int] = []
    names_blob = bytearray()
    for _, name, _ in files:
        name_offsets.append(entries_end + len(names_blob))
        names_blob.extend(name.encode("utf-16-le") + b"\x00\x00")

    # Align data_start to 16 bytes
    data_start = (entries_end + len(names_blob) + 15) & ~15
    pre_data_pad = b"\x00" * (data_start - (entries_end + len(names_blob)))

    data_offsets: list[int] = []
    data_blob = bytearray()
    for _, _, content in files:
        # Align each file payload to 16 bytes
        rem = len(data_blob) % 16
        if rem:
            data_blob.extend(b"\x00" * (16 - rem))
        data_offsets.append(data_start + len(data_blob))
        data_blob.extend(content)

    hdr = bytearray(header_size)
    hdr[0x00:0x04] = b"BND4"
    hdr[0x04] = 0
    hdr[0x05] = 0
    struct.pack_into("<I", hdr, 0x08, 0x00010000)  # LE + BitBigEndian=False
    struct.pack_into("<i", hdr, 0x0C, len(files))
    struct.pack_into("<q", hdr, 0x10, 0x40)
    hdr[0x18:0x20] = b"07D7R6\x00\x00"
    struct.pack_into("<q", hdr, 0x20, entry_size)
    struct.pack_into("<q", hdr, 0x28, data_start)
    hdr[0x30] = 1  # Unicode (UTF-16LE)
    hdr[0x31] = 0x74  # DS3 Data0.bdt format byte (reversed = 0x2E)
    hdr[0x32] = 0x00  # Extended

    entry_table = bytearray()
    for (fid, _, content), d_off, n_off in zip(files, data_offsets, name_offsets):
        # flags=0x40 (reversed 0x02, uncompressed), pad(3), -1, compSize, uncompSize, dataOff, id, nameOff
        entry_table.extend(
            struct.pack("<BBBBiqqIiI", 0x40, 0, 0, 0, -1, len(content), len(content), d_off, fid, n_off)
        )

    return bytes(hdr) + bytes(entry_table) + bytes(names_blob) + pre_data_pad + bytes(data_blob)


def _build_synthetic_data0_bdt(padding_mode: str = "pkcs7") -> tuple[bytes, bytes]:
    """Create a realistic synthetic DS3 Data0.bdt with enemy drops, covenant drops, and world loot."""
    rows = [
        # Row 100000: Silver Knight Armor drop lot (repeatable, no covenant item)
        _make_itemlot_row(
            100000,
            [
                (0, CAT_NONE, 900, 0, -1, 0),
                (52000000, CAT_PROTECTOR, 50, 0, -1, 1),
                (52001000, CAT_PROTECTOR, 50, 0, -1, 1),
            ],
        ),
        # Row 100001: Silver Knight Proof of a Concord Kept lot (1% vanilla drop!)
        _make_itemlot_row(
            100001,
            [
                (0, CAT_NONE, 990, 0, -1, 0),
                (372, CAT_GOODS, 10, 0, -1, 1),  # 约定之证
            ],
        ),
        # Row 100100: Carthus Skeleton shared lot (Nothing 94%, Titanite 5%, Vertebra Shackle 1%)
        _make_itemlot_row(
            100100,
            [
                (0, CAT_NONE, 940, 0, -1, 0),
                (1000, CAT_GOODS, 50, 0, -1, 1),  # Titanite Shard
                (374, CAT_GOODS, 10, 0, -1, 1),  # 枷锁脊椎骨
            ],
        ),
        # Row 100200: Lothric Knight Sunlight Medal lot (2% vanilla drop)
        _make_itemlot_row(
            100200,
            [
                (0, CAT_NONE, 980, 0, -1, 0),
                (375, CAT_GOODS, 20, 0, -1, 1),  # 太阳徽章
            ],
        ),
        # Row 100300: Ghru Wolf's Blood Swordgrass lot (3% vanilla drop)
        _make_itemlot_row(
            100300,
            [
                (0, CAT_NONE, 970, 0, -1, 0),
                (366, CAT_GOODS, 30, 0, -1, 1),  # 狼血剑草
            ],
        ),
        # Row 200000: One-time world corpse containing Proof of a Concord Kept (MUST NOT BE TOUCHED)
        _make_itemlot_row(
            200000,
            [
                (372, CAT_GOODS, 1000, 0, -1, 1),
            ],
            get_item_flag_id=13000450,
        ),
        # Row 200001: Per-slot flagged one-time drop (MUST NOT BE TOUCHED)
        _make_itemlot_row(
            200001,
            [
                (0, CAT_NONE, 500, 0, -1, 0),
                (372, CAT_GOODS, 500, 0, 13000499, 1),
            ],
            get_item_flag_id=-1,
        ),
        # Row 300000: Disabled/cut covenant row with basePoint=0 (MUST NOT BE ACTIVATED)
        _make_itemlot_row(
            300000,
            [
                (0, CAT_NONE, 1000, 0, -1, 0),
                (373, CAT_GOODS, 0, 0, -1, 1),  # Pale Tongue disabled
            ],
        ),
        # Row 400000: Weapon drop lot (Lothric Knight Sword 5%)
        _make_itemlot_row(
            400000,
            [
                (0, CAT_NONE, 950, 0, -1, 0),
                (2070000, CAT_WEAPON, 50, 0, -1, 1),
            ],
        ),
    ]

    itemlot_param_bytes = _build_ds3_param("ITEMLOT_PARAM_ST", rows)
    sibling_param_bytes = _build_ds3_param("EQUIP_PARAM_GOODS_ST", [(1, b"\xAA" * 64), (2, b"\xBB" * 64)])

    bnd4_bytes = _build_ds3_bnd4(
        [
            (0, r"N:\FDP\data\INTERROOT_win64\param\GameParam\EquipParamGoods.param", sibling_param_bytes),
            (1, r"N:\FDP\data\INTERROOT_win64\param\GameParam\ItemLotParam.param", itemlot_param_bytes),
        ]
    )
    dcx_bytes = build_ds3_dcx(bnd4_bytes)
    iv = bytes(range(16))
    encrypted = encrypt_ds3_regulation(dcx_bytes, iv=iv, padding_mode=padding_mode, key=DS3_REGULATION_KEY)
    return encrypted, sibling_param_bytes


class TestCrypto(unittest.TestCase):
    def test_nist_sp800_38a_aes256_cbc_vectors(self) -> None:
        """Verify both pure-Python and Windows bcrypt AES-256-CBC against official NIST test vectors."""
        # NIST SP 800-38A Section F.2.5 (CBC-AES256.Encrypt)
        key = bytes.fromhex(
            "603deb1015ca71be2b73aef0857d7781"
            "1f352c073b6108d72d9810a30914dff4"
        )
        iv = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        plaintext = bytes.fromhex(
            "6bc1bee22e409f96e93d7e117393172a"
            "ae2d8a571e03ac9c9eb76fac45af8e51"
            "30c81c46a35ce411e5fbc1191a0a52ef"
            "f69f2445df4f9b17ad2b417be66c3710"
        )
        expected_ct = bytes.fromhex(
            "f58c4c04d6e5f1ba779eabfb5f7bfbd6"
            "9cfc4e967edb808d679f777bc6702c7d"
            "39f23369a9d9bacfa530e26304231461"
            "b2eb05e2c39be9fcda6c19078c6a9d1b"
        )

        ct_pure = aes256_cbc_encrypt_pure(key, iv, plaintext)
        self.assertEqual(ct_pure, expected_ct)
        self.assertEqual(aes256_cbc_decrypt_pure(key, iv, expected_ct), plaintext)

        ct_raw = aes256_cbc_encrypt_raw(key, iv, plaintext)
        self.assertEqual(ct_raw, expected_ct)
        self.assertEqual(aes256_cbc_decrypt_raw(key, iv, expected_ct), plaintext)

    def test_ds3_regulation_roundtrip_both_paddings(self) -> None:
        payload = build_ds3_dcx(b"BND4" + os.urandom(4096))
        for pad_mode in ("pkcs7", "zeros"):
            enc = encrypt_ds3_regulation(payload, iv=b"\x11" * 16, padding_mode=pad_mode)
            iv, dec = decrypt_ds3_regulation(enc)
            self.assertEqual(iv, b"\x11" * 16)
            dcx = decompress_dcx(dec)
            self.assertEqual(detect_padding_mode(dec, dcx.total_dcx_size), pad_mode)


class TestItemLotPatching(unittest.TestCase):
    def _decode_rows(self, encrypted_bdt: bytes) -> tuple[dict[int, ItemLotRowData], bytes]:
        _, dec = decrypt_ds3_regulation(encrypted_bdt)
        dcx = decompress_dcx(dec)
        bnd = BND4Archive(dcx.payload)
        sibling = bnd.get_entry_data(bnd.entries[0])
        param = ParamFile(bnd.get_entry_data(bnd.entries[1]))
        out: dict[int, ItemLotRowData] = {}
        for r in param.rows:
            out[r.row_id] = ItemLotRowData.decode(r.row_id, param.get_row_bytes(r), param.endian)
        return out, sibling

    def test_covenant_mode_patches_only_covenants_and_preserves_siblings(self) -> None:
        raw_bdt, orig_sibling = _build_synthetic_data0_bdt("pkcs7")
        patched, summary = patch_regulation_bytes(raw_bdt, mode="covenant")

        self.assertEqual(summary.covenant_rows_modified, 4)
        self.assertEqual(summary.other_rows_modified, 0)
        self.assertEqual(summary.skipped_world_pickups, 2)
        self.assertEqual(summary.padding_mode, "pkcs7")

        rows, new_sibling = self._decode_rows(patched)
        # Sibling param must be 100% bit-for-bit untouched
        self.assertEqual(new_sibling, orig_sibling)

        # Silver Knight armor lot (non-covenant) untouched
        self.assertEqual(rows[100000].base_points[:3], [900, 50, 50])
        # Silver Knight Concord -> 100%
        self.assertEqual(rows[100001].base_points[:2], [0, 1000])
        self.assertEqual(rows[100001].raw_tail, b"\xFF\x00\x00\x00")
        # Carthus Skeleton shared lot -> Shackle 100%, Titanite & Nothing 0
        self.assertEqual(rows[100100].base_points[:3], [0, 0, 1000])
        # Lothric Knight Sunlight Medal -> 100%
        self.assertEqual(rows[100200].base_points[:2], [0, 1000])
        # Ghru Swordgrass -> 100%
        self.assertEqual(rows[100300].base_points[:2], [0, 1000])
        # World pickup untouched
        self.assertEqual(rows[200000].get_item_flag_id, 13000450)
        self.assertEqual(rows[200000].base_points[0], 1000)
        # Per-slot flagged drop untouched
        self.assertEqual(rows[200001].base_points[:2], [500, 500])
        # Disabled row with basePoint=0 NOT activated
        self.assertEqual(rows[300000].base_points[:2], [1000, 0])
        # Weapon drop untouched
        self.assertEqual(rows[400000].base_points[:2], [950, 50])

        report = format_patch_report(summary)
        self.assertIn("约定之证", report)
        self.assertIn("枷锁脊椎骨", report)
        self.assertIn("100.00%", report)

    def test_covenant_filter_and_quantity(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt("zeros")
        patched, summary = patch_regulation_bytes(
            raw_bdt,
            mode="covenant",
            covenant_keys=["concord"],
            covenant_quantity=5,
        )
        self.assertEqual(summary.covenant_rows_modified, 1)
        self.assertEqual(summary.padding_mode, "zeros")

        rows, _ = self._decode_rows(patched)
        self.assertEqual(rows[100001].base_points[:2], [0, 1000])
        self.assertEqual(rows[100001].item_nums[1], 5)
        # Shackle untouched because only concord was requested
        self.assertEqual(rows[100100].base_points[:3], [940, 50, 10])

    def test_all_mode_covenant_priority(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched, summary = patch_regulation_bytes(raw_bdt, mode="all")
        self.assertEqual(summary.covenant_rows_modified, 4)
        self.assertEqual(summary.other_rows_modified, 2)  # rows 100000 (armor) & 400000 (weapon)

        rows, _ = self._decode_rows(patched)
        # Armor lot: nothing removed, armor pieces keep 50/50 ratio
        self.assertEqual(rows[100000].base_points[:3], [0, 50, 50])
        # Shared shackle lot: shackle prioritized to 100%
        self.assertEqual(rows[100100].base_points[:3], [0, 0, 1000])
        # Weapon lot: nothing removed -> weapon 100%
        self.assertEqual(rows[400000].base_points[:2], [0, 50])

    def test_all_fair_mode_preserves_relative_weights(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched, summary = patch_regulation_bytes(raw_bdt, mode="all-fair")
        self.assertEqual(summary.covenant_rows_modified, 0)
        self.assertEqual(summary.other_rows_modified, 6)

        rows, _ = self._decode_rows(patched)
        # Shared Carthus Skeleton lot: nothing removed, Titanite 50 vs Shackle 10 preserved
        self.assertEqual(rows[100100].base_points[:3], [0, 50, 10])
        # Dedicated Concord lot: nothing removed, Concord stays 10 -> 10/10 = 100%!
        self.assertEqual(rows[100001].base_points[:2], [0, 10])

    def test_extra_goods_ids(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched, summary = patch_regulation_bytes(
            raw_bdt,
            mode="covenant",
            covenant_keys=["concord"],
            extra_goods_ids=[1000],  # Titanite Shard in row 100100
        )
        self.assertEqual(summary.covenant_rows_modified, 2)
        rows, _ = self._decode_rows(patched)
        self.assertEqual(rows[100100].base_points[:3], [0, 1000, 0])

    def test_inspect_readonly(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        info = inspect_regulation_bytes(raw_bdt)
        self.assertEqual(info["row_count"], 9)
        self.assertEqual(info["row_size"], 152)
        hits = info["covenant_hits"]
        assert isinstance(hits, dict)
        self.assertEqual(len(hits["约定之证"]), 3)  # 1 repeatable + 2 one-time

    def test_layout_validation_rejects_corrupted_categories(self) -> None:
        bad_row = bytearray(152)
        struct.pack_into("<8i", bad_row, 0x20, 123, 456, 789, 111, 222, 333, 444, 555)
        bad_param = _build_ds3_param("ITEMLOT_PARAM_ST", [(1, bytes(bad_row))])
        bad_bnd = _build_ds3_bnd4([(0, "ItemLotParam.param", bad_param)])
        bad_enc = encrypt_ds3_regulation(build_ds3_dcx(bad_bnd))
        with self.assertRaises(ItemLotError):
            patch_regulation_bytes(bad_enc)

    def test_cli_end_to_end(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            in_bdt = tmp_path / "Data0.bdt"
            in_bdt.write_bytes(raw_bdt)
            out_dir = tmp_path / "out_mod"

            self.assertEqual(cli_main(["--list-covenants"]), 0)
            self.assertEqual(cli_main(["--inspect", "-i", str(in_bdt)]), 0)
            self.assertEqual(
                cli_main(["-i", str(in_bdt), "-o", str(out_dir), "-m", "covenant"]),
                0,
            )

            self.assertTrue((out_dir / "mod" / "Data0.bdt").is_file())
            self.assertTrue((out_dir / "modengine.ini").is_file())
            self.assertTrue((out_dir / "patch_report.txt").is_file())
            self.assertIn("blockNetworkAccess=1", (out_dir / "modengine.ini").read_text(encoding="utf-8"))

    def test_portable_install_and_restore_roundtrip(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched_cov, _ = patch_regulation_bytes(raw_bdt, mode="covenant")
        patched_all, _ = patch_regulation_bytes(raw_bdt, mode="all")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            game_bdt = tmp_path / "Game" / "Data0.bdt"
            game_bdt.parent.mkdir(parents=True)
            game_bdt.write_bytes(raw_bdt)
            orig_sha = sha256_file(game_bdt)

            mod1 = tmp_path / "cov.bdt"
            mod1.write_bytes(patched_cov)
            mod2 = tmp_path / "all.bdt"
            mod2.write_bytes(patched_all)
            bak_dir = tmp_path / "backup"

            mf1 = install_patched_data0(game_bdt, mod1, "covenant", backup_dir=bak_dir)
            self.assertEqual(mf1["original_sha256"], orig_sha)
            self.assertEqual(sha256_file(game_bdt), sha256_file(mod1))

            # Re-install with a second mode must NOT overwrite pristine original backup
            mf2 = install_patched_data0(game_bdt, mod2, "all", backup_dir=bak_dir)
            self.assertEqual(mf2["original_sha256"], orig_sha)
            self.assertEqual(sha256_file(game_bdt), sha256_file(mod2))

            # Restore must bring back exact original bytes and remove .bak
            rc = restore_original_data0(backup_dir=bak_dir)
            self.assertEqual(rc, 0)
            self.assertEqual(sha256_file(game_bdt), orig_sha)
            self.assertFalse(Path(f"{game_bdt}.bak").exists())

    def test_service_inspect_and_generate(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            in_bdt = tmp_path / "Data0.bdt"
            in_bdt.write_bytes(raw_bdt)
            report = inspect_data0(in_bdt)
            self.assertIn("约定之证", report.text)
            generated = generate_mod(in_bdt, output=tmp_path / "out_mod", mode="covenant")
            self.assertTrue(generated.patched_bdt.is_file())
            self.assertIn("blockNetworkAccess=1", generated.modengine_ini.read_text(encoding="utf-8"))
            self.assertGreater(generated.summary.modified_rows, 0)

    def test_default_launch_opens_gui_not_cli(self) -> None:
        self.assertFalse(_wants_cli([]))
        self.assertFalse(_wants_cli(["--gui"]))
        self.assertTrue(_wants_cli(["--inspect", "-i", "Data0.bdt"]))
        self.assertTrue(_wants_cli(["--restore"]))
        self.assertTrue(app_root().is_dir())
        self.assertEqual(output_dir().name, "output")


if __name__ == "__main__":
    unittest.main()
