"""Comprehensive unit & end-to-end tests for the drop helper module in ds3_toolbox."""

from __future__ import annotations

import os
from pathlib import Path
import struct
import tempfile
import unittest

from ds3_toolbox.cli import _wants_cli, main as cli_main
from ds3_toolbox.drop.bnd4 import BND4Archive
from ds3_toolbox.drop.crypto import (
    DS3_REGULATION_KEY,
    aes256_cbc_decrypt_pure,
    aes256_cbc_decrypt_raw,
    aes256_cbc_encrypt_pure,
    aes256_cbc_encrypt_raw,
    decrypt_ds3_regulation,
    detect_padding_mode,
    encrypt_ds3_regulation,
)
from ds3_toolbox.drop.dcx import build_ds3_dcx, decompress_dcx
from ds3_toolbox.drop.item_lot import (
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
from ds3_toolbox.drop.param import ParamFile
from ds3_toolbox.drop.service import (
    DropModError,
    classify_data0,
    clear_data0_classify_cache,
    detect_modified_drop_quantity,
    ensure_original_backup,
    generate_mod,
    get_backup_status,
    inspect_data0,
    install_patched_data0,
    restore_original_data0,
    sha256_file,
)
from ds3_toolbox.i18n import reset_for_tests
from ds3_toolbox.paths import app_root, output_dir


def _make_itemlot_row(
    row_id: int,
    slots: list[tuple[int, int, int, int, int, int]],
    get_item_flag_id: int = -1,
    tail: bytes = b"\xFF\x00\x00\x00",
) -> tuple[int, bytes]:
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
    header_size = 0x40
    row_headers_size = len(rows) * 24
    data_start = header_size + row_headers_size
    data_blob = bytearray()
    row_offsets: list[int] = []
    for _, raw in rows:
        row_offsets.append(data_start + len(data_blob))
        data_blob.extend(raw)
    strings_offset = data_start + len(data_blob)
    strings_blob = b"\x00\x00"

    hdr = bytearray(header_size)
    struct.pack_into("<I", hdr, 0x00, strings_offset)
    struct.pack_into("<H", hdr, 0x04, 0)
    struct.pack_into("<h", hdr, 0x06, 0)
    struct.pack_into("<h", hdr, 0x08, 3)
    struct.pack_into("<H", hdr, 0x0A, len(rows))
    pt_bytes = param_type.encode("ascii")[:32]
    hdr[0x0C : 0x0C + len(pt_bytes)] = pt_bytes
    hdr[0x2C] = 0x00
    hdr[0x2D] = 0x07
    hdr[0x2E] = 0x01
    hdr[0x2F] = 0x03
    struct.pack_into("<q", hdr, 0x30, data_start)
    struct.pack_into("<q", hdr, 0x38, 0)

    row_table = bytearray()
    for (row_id, _), off in zip(rows, row_offsets):
        row_table.extend(struct.pack("<iiqq", row_id, 0, off, strings_offset))

    return bytes(hdr) + bytes(row_table) + bytes(data_blob) + strings_blob


def _build_ds3_bnd4(files: list[tuple[int, str, bytes]]) -> bytes:
    header_size = 0x40
    entry_size = 0x24
    entries_end = header_size + len(files) * entry_size

    name_offsets: list[int] = []
    names_blob = bytearray()
    for _, name, _ in files:
        name_offsets.append(entries_end + len(names_blob))
        names_blob.extend(name.encode("utf-16-le") + b"\x00\x00")

    data_start = (entries_end + len(names_blob) + 15) & ~15
    pre_data_pad = b"\x00" * (data_start - (entries_end + len(names_blob)))

    data_offsets: list[int] = []
    data_blob = bytearray()
    for _, _, content in files:
        rem = len(data_blob) % 16
        if rem:
            data_blob.extend(b"\x00" * (16 - rem))
        data_offsets.append(data_start + len(data_blob))
        data_blob.extend(content)

    hdr = bytearray(header_size)
    hdr[0x00:0x04] = b"BND4"
    struct.pack_into("<I", hdr, 0x08, 0x00010000)
    struct.pack_into("<i", hdr, 0x0C, len(files))
    struct.pack_into("<q", hdr, 0x10, 0x40)
    hdr[0x18:0x20] = b"07D7R6\x00\x00"
    struct.pack_into("<q", hdr, 0x20, entry_size)
    struct.pack_into("<q", hdr, 0x28, data_start)
    hdr[0x30] = 1
    hdr[0x31] = 0x74
    hdr[0x32] = 0x00

    entry_table = bytearray()
    for (fid, _, content), d_off, n_off in zip(files, data_offsets, name_offsets):
        entry_table.extend(
            struct.pack("<BBBBiqqIiI", 0x40, 0, 0, 0, -1, len(content), len(content), d_off, fid, n_off)
        )

    return bytes(hdr) + bytes(entry_table) + bytes(names_blob) + pre_data_pad + bytes(data_blob)


def _build_synthetic_data0_bdt(padding_mode: str = "pkcs7") -> tuple[bytes, bytes]:
    rows = [
        _make_itemlot_row(
            100000,
            [(0, CAT_NONE, 900, 0, -1, 0), (52000000, CAT_PROTECTOR, 50, 0, -1, 1), (52001000, CAT_PROTECTOR, 50, 0, -1, 1)],
        ),
        _make_itemlot_row(
            100001,
            [(0, CAT_NONE, 990, 0, -1, 0), (372, CAT_GOODS, 10, 0, -1, 1)],
        ),
        _make_itemlot_row(
            100100,
            [(0, CAT_NONE, 940, 0, -1, 0), (1000, CAT_GOODS, 50, 0, -1, 1), (374, CAT_GOODS, 10, 0, -1, 1)],
        ),
        _make_itemlot_row(
            100200,
            [(0, CAT_NONE, 980, 0, -1, 0), (375, CAT_GOODS, 20, 0, -1, 1)],
        ),
        _make_itemlot_row(
            100300,
            [(0, CAT_NONE, 970, 0, -1, 0), (366, CAT_GOODS, 30, 0, -1, 1)],
        ),
        _make_itemlot_row(
            200000,
            [(372, CAT_GOODS, 1000, 0, -1, 1)],
            get_item_flag_id=13000450,
        ),
        _make_itemlot_row(
            200001,
            [(0, CAT_NONE, 500, 0, -1, 0), (372, CAT_GOODS, 500, 0, 13000499, 1)],
            get_item_flag_id=-1,
        ),
        _make_itemlot_row(
            300000,
            [(0, CAT_NONE, 1000, 0, -1, 0), (373, CAT_GOODS, 0, 0, -1, 1)],
        ),
        _make_itemlot_row(
            400000,
            [(0, CAT_NONE, 950, 0, -1, 0), (2070000, CAT_WEAPON, 50, 0, -1, 1)],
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
    encrypted = encrypt_ds3_regulation(dcx_bytes, iv=bytes(range(16)), padding_mode=padding_mode, key=DS3_REGULATION_KEY)
    return encrypted, sibling_param_bytes


class TestCrypto(unittest.TestCase):
    def test_nist_sp800_38a_aes256_cbc_vectors(self) -> None:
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
        self.assertEqual(aes256_cbc_encrypt_pure(key, iv, plaintext), expected_ct)
        self.assertEqual(aes256_cbc_decrypt_pure(key, iv, expected_ct), plaintext)
        self.assertEqual(aes256_cbc_encrypt_raw(key, iv, plaintext), expected_ct)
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
    def setUp(self) -> None:
        reset_for_tests(preference="zh-CN", locale_code="zh-CN")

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

        rows, new_sibling = self._decode_rows(patched)
        self.assertEqual(new_sibling, orig_sibling)
        self.assertEqual(rows[100000].base_points[:3], [900, 50, 50])
        self.assertEqual(rows[100001].base_points[:2], [0, 1000])
        self.assertEqual(rows[100100].base_points[:3], [0, 0, 1000])
        self.assertEqual(rows[100200].base_points[:2], [0, 1000])
        self.assertEqual(rows[100300].base_points[:2], [0, 1000])
        self.assertEqual(rows[200000].base_points[0], 1000)
        self.assertEqual(rows[200001].base_points[:2], [500, 500])
        self.assertEqual(rows[300000].base_points[:2], [1000, 0])
        self.assertEqual(rows[400000].base_points[:2], [950, 50])

        report = format_patch_report(summary)
        self.assertIn("约定之证", report)
        self.assertIn("100.00%", report)

    def test_covenant_filter_and_quantity(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt("zeros")
        patched, summary = patch_regulation_bytes(raw_bdt, mode="covenant", covenant_keys=["concord"], covenant_quantity=5)
        self.assertEqual(summary.covenant_rows_modified, 1)
        rows, _ = self._decode_rows(patched)
        self.assertEqual(rows[100001].base_points[:2], [0, 1000])
        self.assertEqual(rows[100001].item_nums[1], 5)
        self.assertEqual(rows[100100].base_points[:3], [940, 50, 10])

    def test_all_and_all_fair_modes(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched_all, sum_all = patch_regulation_bytes(raw_bdt, mode="all")
        self.assertEqual(sum_all.covenant_rows_modified, 4)
        self.assertEqual(sum_all.other_rows_modified, 2)
        rows_all, _ = self._decode_rows(patched_all)
        self.assertEqual(rows_all[100000].base_points[:3], [0, 50, 50])
        self.assertEqual(rows_all[100100].base_points[:3], [0, 0, 1000])

        patched_fair, sum_fair = patch_regulation_bytes(raw_bdt, mode="all-fair")
        self.assertEqual(sum_fair.covenant_rows_modified, 0)
        self.assertEqual(sum_fair.other_rows_modified, 6)
        rows_fair, _ = self._decode_rows(patched_fair)
        self.assertEqual(rows_fair[100100].base_points[:3], [0, 50, 10])

    def test_extra_goods_and_validation(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        patched, summary = patch_regulation_bytes(raw_bdt, mode="covenant", covenant_keys=["concord"], extra_goods_ids=[1000])
        self.assertEqual(summary.covenant_rows_modified, 2)
        rows, _ = self._decode_rows(patched)
        self.assertEqual(rows[100100].base_points[:3], [0, 1000, 0])

        bad_row = bytearray(152)
        struct.pack_into("<8i", bad_row, 0x20, 123, 456, 789, 111, 222, 333, 444, 555)
        bad_enc = encrypt_ds3_regulation(
            build_ds3_dcx(_build_ds3_bnd4([(0, "ItemLotParam.param", _build_ds3_param("ITEMLOT_PARAM_ST", [(1, bytes(bad_row))]))]))
        )
        with self.assertRaises(ItemLotError):
            patch_regulation_bytes(bad_enc)

    def test_inspect_generate_install_restore_and_cli(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            game_bdt = tmp_path / "Game" / "Data0.bdt"
            game_bdt.parent.mkdir(parents=True)
            game_bdt.write_bytes(raw_bdt)
            orig_sha = sha256_file(game_bdt)

            out_dir = tmp_path / "out_mod"
            self.assertEqual(cli_main(["--list-covenants"]), 0)
            self.assertEqual(cli_main(["drop", "--inspect", "-i", str(game_bdt)]), 0)
            self.assertEqual(cli_main(["drop", "-i", str(game_bdt), "-o", str(out_dir), "-m", "covenant"]), 0)
            self.assertTrue((out_dir / "mod" / "Data0.bdt").is_file())
            self.assertIn("blockNetworkAccess=1", (out_dir / "modengine.ini").read_text(encoding="utf-8"))

            report = inspect_data0(game_bdt)
            self.assertIn("约定之证", report.text)
            generated = generate_mod(game_bdt, output=tmp_path / "svc_out", mode="covenant")
            self.assertGreater(generated.summary.modified_rows, 0)

            bak_dir = tmp_path / "backup"
            self.assertFalse(get_backup_status(target_path=game_bdt, backup_dir_override=bak_dir).has_backup)
            mf = install_patched_data0(game_bdt, generated.patched_bdt, "covenant", backup_dir_override=bak_dir)
            self.assertEqual(mf["original_sha256"], orig_sha)
            self.assertTrue(get_backup_status(target_path=game_bdt, backup_dir_override=bak_dir).has_backup)

            res = restore_original_data0(backup_dir_override=bak_dir)
            self.assertTrue(res.ok)
            self.assertEqual(sha256_file(game_bdt), orig_sha)
            self.assertFalse(Path(f"{game_bdt}.bak").exists())

    def test_detects_modified_file_and_never_backs_up_patched_bytes(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            game_bdt = tmp_path / "Game" / "Data0.bdt"
            game_bdt.parent.mkdir(parents=True)
            game_bdt.write_bytes(raw_bdt)
            orig_sha = sha256_file(game_bdt)
            bak_dir = tmp_path / "backup"

            self.assertEqual(classify_data0(game_bdt, backup_dir_override=bak_dir).kind, "vanilla")
            ensure_original_backup(game_bdt, backup_dir_override=bak_dir)
            generated = generate_mod(game_bdt, output=tmp_path / "svc_out", mode="covenant")
            install_patched_data0(game_bdt, generated.patched_bdt, "covenant", backup_dir_override=bak_dir)
            self.assertEqual(classify_data0(game_bdt, backup_dir_override=bak_dir).kind, "modified")
            self.assertEqual(sha256_file(bak_dir / "Data0.bdt.original"), orig_sha)

            generated_again = generate_mod(
                bak_dir / "Data0.bdt.original",
                output=tmp_path / "svc_out2",
                mode="covenant",
                quantity=2,
            )
            install_patched_data0(game_bdt, generated_again.patched_bdt, "covenant", backup_dir_override=bak_dir)
            self.assertEqual(sha256_file(bak_dir / "Data0.bdt.original"), orig_sha)

            restored = restore_original_data0(target_path=game_bdt, backup_dir_override=bak_dir)
            self.assertTrue(restored.ok)
            self.assertEqual(sha256_file(game_bdt), orig_sha)

            patched_only = tmp_path / "patched_only" / "Data0.bdt"
            patched_only.parent.mkdir(parents=True)
            patched_only.write_bytes(generated.patched_bdt.read_bytes())
            empty_bak = tmp_path / "empty_backup"
            self.assertEqual(classify_data0(patched_only, backup_dir_override=empty_bak).kind, "modified_no_backup")
            with self.assertRaises(DropModError):
                ensure_original_backup(patched_only, backup_dir_override=empty_bak)

    def test_detects_modified_quantity_from_current_file(self) -> None:
        raw_bdt, _ = _build_synthetic_data0_bdt()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            game_bdt = tmp_path / "Game" / "Data0.bdt"
            game_bdt.parent.mkdir(parents=True)
            game_bdt.write_bytes(raw_bdt)
            bak_dir = tmp_path / "backup"
            clear_data0_classify_cache()
            self.assertIsNone(detect_modified_drop_quantity(game_bdt))
            generated = generate_mod(game_bdt, output=tmp_path / "svc_out", mode="covenant", quantity=3)
            install_patched_data0(game_bdt, generated.patched_bdt, "covenant", backup_dir_override=bak_dir)
            clear_data0_classify_cache()
            self.assertEqual(classify_data0(game_bdt, backup_dir_override=bak_dir).kind, "modified")
            self.assertEqual(detect_modified_drop_quantity(game_bdt), 3)

    def test_paths_and_cli_detection(self) -> None:
        self.assertFalse(_wants_cli([]))
        self.assertFalse(_wants_cli(["--gui"]))
        self.assertTrue(_wants_cli(["--inspect", "-i", "Data0.bdt"]))
        self.assertTrue(_wants_cli(["--restore"]))
        self.assertTrue(app_root().is_dir())
        self.assertEqual(output_dir().name, "output")


if __name__ == "__main__":
    unittest.main()
