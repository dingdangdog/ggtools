"""Dark Souls III ItemLotParam parsing, validation, and guaranteed-drop patching."""

from __future__ import annotations

from dataclasses import dataclass, field
import struct
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .bnd4 import BND4Archive, BND4Entry
from .crypto import (
    DS3_REGULATION_KEY,
    decrypt_ds3_regulation,
    detect_padding_mode,
    encrypt_ds3_regulation,
)
from .dcx import decompress_dcx
from ..i18n import current_locale, t
from .param import ParamFile


class ItemLotError(ValueError):
    """Raised when ItemLotParam cannot be found or fails structural validation."""


# Dark Souls III ItemLotParam category enum (s32)
CAT_NONE = -1
CAT_WEAPON = 0x00000000
CAT_PROTECTOR = 0x10000000
CAT_ACCESSORY = 0x20000000
CAT_GOODS = 0x40000000

VALID_CATEGORIES: Set[int] = {
    CAT_NONE,
    CAT_WEAPON,
    CAT_PROTECTOR,
    CAT_ACCESSORY,
    CAT_GOODS,
}

CATEGORY_NAME_KEYS: Dict[int, str] = {
    CAT_NONE: "lot.cat_none",
    CAT_WEAPON: "lot.cat_weapon",
    CAT_PROTECTOR: "lot.cat_protector",
    CAT_ACCESSORY: "lot.cat_accessory",
    CAT_GOODS: "lot.cat_goods",
}


def category_name(category: int) -> str:
    key = CATEGORY_NAME_KEYS.get(category)
    return t(key) if key else str(category)


def covenant_display_name(item: CovenantItem) -> str:
    loc = current_locale()
    if loc == "zh-CN":
        return item.name_zh
    if loc == "ja":
        return t(f"item.{item.key}")
    return item.name_en

MIN_ITEMLOT_ROW_SIZE = 0x94  # 148 bytes (DS3 is typically 148 or 152 bytes)
MAX_ITEMLOT_ROW_SIZE = 0xB0


@dataclass(frozen=True)
class CovenantItem:
    key: str
    item_id: int
    name_zh: str
    name_en: str
    enemy_hint_zh: str
    category: int = CAT_GOODS


# All farmable Dark Souls III Covenant Offering items (EquipParamGoods, category 0x40000000)
COVENANT_ITEMS: Tuple[CovenantItem, ...] = (
    CovenantItem(
        key="concord",
        item_id=372,  # 0x174
        name_zh="约定之证",
        name_en="Proof of a Concord Kept",
        enemy_hint_zh="亚诺尔隆德 银骑士 (暗月之剑 / 青教守护者)",
    ),
    CovenantItem(
        key="shackle",
        item_id=374,  # 0x176
        name_zh="枷锁脊椎骨",
        name_en="Vertebra Shackle",
        enemy_hint_zh="卡萨斯地下墓地 红眼骷髅剑士 (累积者)",
    ),
    CovenantItem(
        key="sunlight",
        item_id=375,  # 0x177
        name_zh="太阳徽章",
        name_en="Sunlight Medal",
        enemy_hint_zh="洛斯里克城 洛斯里克骑士 (太阳战士)",
    ),
    CovenantItem(
        key="swordgrass",
        item_id=366,  # 0x16E
        name_zh="狼血剑草",
        name_en="Wolf's Blood Swordgrass",
        enemy_hint_zh="法兰要塞 咕噜 (法兰守卫)",
    ),
    CovenantItem(
        key="dregs",
        item_id=367,  # 0x16F
        name_zh="人心沉淀物",
        name_en="Human Dregs",
        enemy_hint_zh="教宗沙力万后院 / 亚诺尔隆德 幽邃主教 (吞噬神明的守护人)",
    ),
    CovenantItem(
        key="tongue",
        item_id=373,  # 0x175
        name_zh="发青舌头",
        name_en="Pale Tongue",
        enemy_hint_zh="法兰要塞外围 吸魂鬼 (罗莎莉亚的指头)",
    ),
    CovenantItem(
        key="ornament",
        item_id=379,  # 0x17B
        name_zh="费莲诺尔枪饰",
        name_en="Filianore's Spear Ornament",
        enemy_hint_zh="环印城 环印骑士 (教会之枪, DLC2)",
    ),
)

COVENANT_BY_KEY: Dict[str, CovenantItem] = {c.key: c for c in COVENANT_ITEMS}
COVENANT_BY_ID: Dict[int, CovenantItem] = {c.item_id: c for c in COVENANT_ITEMS}


@dataclass
class ItemLotRowData:
    """Decoded fields of a single DS3 ItemLotParam row (8 slots)."""

    row_id: int
    raw_tail: bytes  # Bytes after 0x94 preserved verbatim (e.g., ClearCount + padding)
    item_ids: List[int]
    categories: List[int]
    base_points: List[int]
    cumulate_points: List[int]
    slot_flags: List[int]
    get_item_flag_id: int
    cumulate_num_flag_id: int
    cumulate_num_max: int
    rarity: int
    item_nums: List[int]
    enable_luck_bits: int
    cumulate_reset_bits: int

    @classmethod
    def decode(cls, row_id: int, raw: bytes, endian: str = "<") -> "ItemLotRowData":
        if len(raw) < MIN_ITEMLOT_ROW_SIZE:
            raise ItemLotError(f"ItemLotParam row {row_id} too short ({len(raw)} bytes).")
        item_ids = list(struct.unpack_from(f"{endian}8i", raw, 0x00))
        categories = list(struct.unpack_from(f"{endian}8i", raw, 0x20))
        base_points = list(struct.unpack_from(f"{endian}8H", raw, 0x40))
        cumulate_points = list(struct.unpack_from(f"{endian}8H", raw, 0x50))
        slot_flags = list(struct.unpack_from(f"{endian}8i", raw, 0x60))
        get_item_flag_id, cumulate_num_flag_id = struct.unpack_from(f"{endian}2i", raw, 0x80)
        cumulate_num_max, rarity = struct.unpack_from(f"{endian}Bb", raw, 0x88)
        item_nums = list(struct.unpack_from(f"{endian}8B", raw, 0x8A))
        enable_luck_bits, cumulate_reset_bits = struct.unpack_from(f"{endian}2B", raw, 0x92)
        raw_tail = raw[0x94:]
        return cls(
            row_id=row_id,
            raw_tail=raw_tail,
            item_ids=item_ids,
            categories=categories,
            base_points=base_points,
            cumulate_points=cumulate_points,
            slot_flags=slot_flags,
            get_item_flag_id=get_item_flag_id,
            cumulate_num_flag_id=cumulate_num_flag_id,
            cumulate_num_max=cumulate_num_max,
            rarity=rarity,
            item_nums=item_nums,
            enable_luck_bits=enable_luck_bits,
            cumulate_reset_bits=cumulate_reset_bits,
        )

    def encode(self, endian: str = "<") -> bytes:
        buf = bytearray(0x94 + len(self.raw_tail))
        struct.pack_into(f"{endian}8i", buf, 0x00, *self.item_ids)
        struct.pack_into(f"{endian}8i", buf, 0x20, *self.categories)
        struct.pack_into(f"{endian}8H", buf, 0x40, *self.base_points)
        struct.pack_into(f"{endian}8H", buf, 0x50, *self.cumulate_points)
        struct.pack_into(f"{endian}8i", buf, 0x60, *self.slot_flags)
        struct.pack_into(f"{endian}2i", buf, 0x80, self.get_item_flag_id, self.cumulate_num_flag_id)
        struct.pack_into(f"{endian}Bb", buf, 0x88, self.cumulate_num_max, self.rarity)
        struct.pack_into(f"{endian}8B", buf, 0x8A, *self.item_nums)
        struct.pack_into(f"{endian}2B", buf, 0x92, self.enable_luck_bits, self.cumulate_reset_bits)
        buf[0x94:] = self.raw_tail
        return bytes(buf)

    def is_empty_slot(self, idx: int) -> bool:
        return self.categories[idx] == CAT_NONE or self.item_ids[idx] <= 0

    def is_real_item_slot(self, idx: int) -> bool:
        return (self.categories[idx] in VALID_CATEGORIES) and (not self.is_empty_slot(idx))

    @property
    def is_repeatable_drop(self) -> bool:
        """World pickups, chests, quests, and one-time boss rewards have getItemFlagId > 0."""
        return self.get_item_flag_id <= 0


@dataclass
class RowPatchChange:
    row_id: int
    reason: str
    matched_items: List[str]
    old_total_points: int
    old_target_points: int
    new_total_points: int
    new_target_points: int
    old_qty: Optional[int] = None
    new_qty: Optional[int] = None

    @property
    def old_chance_pct(self) -> float:
        return (self.old_target_points / self.old_total_points * 100.0) if self.old_total_points > 0 else 0.0

    @property
    def new_chance_pct(self) -> float:
        return (self.new_target_points / self.new_total_points * 100.0) if self.new_total_points > 0 else 0.0


@dataclass
class PatchSummary:
    mode: str
    total_rows: int
    modified_rows: int
    covenant_rows_modified: int
    other_rows_modified: int
    skipped_world_pickups: int
    padding_mode: str
    itemlot_entry_name: str
    itemlot_row_size: int
    covenant_counts: Dict[str, int] = field(default_factory=dict)
    changes: List[RowPatchChange] = field(default_factory=list)


def find_item_lot_entry(archive: BND4Archive) -> BND4Entry:
    """Locate ItemLotParam.param inside a DS3 BND4 regulation archive."""
    entry = archive.find_entry_by_suffix("itemlotparam.param")
    if entry is not None:
        return entry
    # Fallback: scan all .param entries for ITEMLOT_PARAM_ST header
    for cand in archive.entries:
        if not cand.name.lower().endswith(".param"):
            continue
        try:
            pf = ParamFile(archive.get_entry_data(cand))
            if pf.param_type.upper().startswith("ITEMLOT_PARAM_ST"):
                return cand
        except Exception:
            continue
    raise ItemLotError("Could not locate ItemLotParam.param inside Data0.bdt.")


def validate_item_lot_param(param: ParamFile) -> None:
    """Strictly verify PARAM header & ItemLotParam binary layout before editing."""
    if not param.param_type.upper().startswith("ITEMLOT_PARAM_ST"):
        raise ItemLotError(
            f"Unexpected PARAM type {param.param_type!r} (expected 'ITEMLOT_PARAM_ST')."
        )
    if param.row_count == 0:
        raise ItemLotError("ItemLotParam contains 0 rows.")
    if not (MIN_ITEMLOT_ROW_SIZE <= param.row_size <= MAX_ITEMLOT_ROW_SIZE):
        raise ItemLotError(
            f"Unexpected ItemLotParam row size: {param.row_size} bytes "
            f"(expected {MIN_ITEMLOT_ROW_SIZE}..{MAX_ITEMLOT_ROW_SIZE})."
        )

    valid_slots = 0
    total_slots = 0
    sample_count = min(param.row_count, 500)
    for row in param.rows[:sample_count]:
        decoded = ItemLotRowData.decode(row.row_id, param.get_row_bytes(row), param.endian)
        for cat in decoded.categories:
            total_slots += 1
            if cat in VALID_CATEGORIES:
                valid_slots += 1

    ratio = valid_slots / total_slots if total_slots else 0.0
    if ratio < 0.95:
        raise ItemLotError(
            f"ItemLotParam layout validation failed: only {ratio:.1%} of sampled category fields "
            f"matched Dark Souls III categories. Aborting to prevent file corruption."
        )


def resolve_target_covenants(covenant_keys: Optional[Sequence[str]] = None) -> Dict[int, CovenantItem]:
    if not covenant_keys:
        return dict(COVENANT_BY_ID)
    result: Dict[int, CovenantItem] = {}
    for raw_key in covenant_keys:
        k = raw_key.strip().lower()
        if not k:
            continue
        if k == "all":
            return dict(COVENANT_BY_ID)
        if k not in COVENANT_BY_KEY:
            valid = ", ".join(COVENANT_BY_KEY.keys())
            raise ValueError(f"Unknown covenant key {raw_key!r}. Valid options: {valid}")
        item = COVENANT_BY_KEY[k]
        result[item.item_id] = item
    if not result:
        return dict(COVENANT_BY_ID)
    return result


def patch_item_lot_param(
    param: ParamFile,
    mode: str = "covenant",
    covenant_keys: Optional[Sequence[str]] = None,
    extra_goods_ids: Optional[Iterable[int]] = None,
    covenant_quantity: Optional[int] = None,
) -> Tuple[int, int, int, Dict[str, int], List[RowPatchChange]]:
    """Patch an in-memory DS3 ItemLotParam according to `mode`.

    Modes:
      - 'covenant': Guaranteed 100% drop for target covenant items (and extra_goods_ids)
                    on all repeatable enemy drop rows that drop them.
      - 'all':      Guaranteed 100% drop on ALL repeatable enemy drop rows by removing
                    empty/nothing slots, AND prioritizing covenant items to 100% on rows
                    where they appear.
      - 'all-fair': Guaranteed 100% drop on ALL repeatable enemy drop rows by removing
                    empty/nothing slots while preserving original relative item weights.

    Returns:
      (covenant_rows_mod, other_rows_mod, skipped_world_pickups, covenant_counts, changes)
    """
    if mode not in ("covenant", "all", "all-fair"):
        raise ValueError(f"Invalid mode {mode!r}. Expected 'covenant', 'all', or 'all-fair'.")

    if covenant_quantity is not None and not (1 <= covenant_quantity <= 99):
        raise ValueError(f"covenant_quantity must be between 1 and 99, got {covenant_quantity}.")

    validate_item_lot_param(param)

    target_covenants = resolve_target_covenants(covenant_keys)
    extra_ids: Set[int] = {int(x) for x in (extra_goods_ids or ())}

    covenant_rows_mod = 0
    other_rows_mod = 0
    skipped_world_pickups = 0
    covenant_counts: Dict[str, int] = {}
    changes: List[RowPatchChange] = []

    for row in param.rows:
        data = ItemLotRowData.decode(row.row_id, param.get_row_bytes(row), param.endian)

        # Find target covenant / extra goods slots in this row that are active (base_point > 0)
        target_slots: List[Tuple[int, str]] = []
        for idx in range(8):
            if data.categories[idx] != CAT_GOODS:
                continue
            item_id = data.item_ids[idx]
            if data.base_points[idx] <= 0:
                continue
            if item_id in target_covenants:
                cov = target_covenants[item_id]
                target_slots.append((idx, f"{covenant_display_name(cov)} ({cov.name_en}, ID={item_id})"))
            elif item_id in extra_ids:
                target_slots.append((idx, t("item.custom", id=item_id)))

        # Never modify one-time world pickups / chests / quest rewards / boss drops
        if not data.is_repeatable_drop:
            if target_slots:
                skipped_world_pickups += 1
            continue

        # Also skip target slots that have per-slot one-time event flags
        repeatable_target_slots = [
            (idx, label) for idx, label in target_slots if data.slot_flags[idx] <= 0
        ]
        if target_slots and not repeatable_target_slots:
            skipped_world_pickups += 1
            continue

        total_points = sum(data.base_points)
        if total_points <= 0:
            continue

        # Case A: Row contains target covenant / extra goods items (in 'covenant' or 'all' mode)
        if repeatable_target_slots and mode in ("covenant", "all"):
            target_indices = {idx for idx, _ in repeatable_target_slots}
            old_target_points = sum(data.base_points[idx] for idx in target_indices)
            non_target_points = total_points - old_target_points

            old_qty = data.item_nums[repeatable_target_slots[0][0]]
            qty_changed = covenant_quantity is not None and any(
                data.item_nums[idx] != covenant_quantity for idx in target_indices
            )

            # Skip if already 100% guaranteed (and quantity doesn't need updating)
            if non_target_points == 0 and not qty_changed:
                continue

            for idx in range(8):
                if idx in target_indices:
                    data.base_points[idx] = 1000
                    data.cumulate_points[idx] = 0
                    if covenant_quantity is not None:
                        data.item_nums[idx] = covenant_quantity
                else:
                    data.base_points[idx] = 0
                    data.cumulate_points[idx] = 0

            param.set_row_bytes(row, data.encode(param.endian))
            covenant_rows_mod += 1

            for idx, label in repeatable_target_slots:
                item_id = data.item_ids[idx]
                if item_id in target_covenants:
                    cname = covenant_display_name(target_covenants[item_id])
                else:
                    cname = f"Goods#{item_id}"
                covenant_counts[cname] = covenant_counts.get(cname, 0) + 1

            new_total = sum(data.base_points)
            new_target = sum(data.base_points[idx] for idx in target_indices)
            new_qty = data.item_nums[repeatable_target_slots[0][0]]
            changes.append(
                RowPatchChange(
                    row_id=row.row_id,
                    reason="誓约/指定道具必定掉落",
                    matched_items=[label for _, label in repeatable_target_slots],
                    old_total_points=total_points,
                    old_target_points=old_target_points,
                    new_total_points=new_total,
                    new_target_points=new_target,
                    old_qty=old_qty,
                    new_qty=new_qty,
                )
            )
            continue

        # Case B: In 'all' or 'all-fair' mode, clear empty/nothing slots on all repeatable enemy drop rows
        if mode in ("all", "all-fair"):
            empty_points = 0
            real_points = 0
            real_labels: List[str] = []
            for idx in range(8):
                pt = data.base_points[idx]
                if pt <= 0:
                    continue
                if data.is_empty_slot(idx):
                    empty_points += pt
                elif data.is_real_item_slot(idx) and data.slot_flags[idx] <= 0:
                    real_points += pt
                    cat_name = category_name(data.categories[idx])
                    if data.categories[idx] == CAT_GOODS and data.item_ids[idx] in COVENANT_BY_ID:
                        cov = COVENANT_BY_ID[data.item_ids[idx]]
                        real_labels.append(f"{covenant_display_name(cov)} (ID={cov.item_id})")
                    else:
                        real_labels.append(f"{cat_name}#{data.item_ids[idx]}")

            if empty_points > 0 and real_points > 0:
                for idx in range(8):
                    if data.is_empty_slot(idx):
                        data.base_points[idx] = 0
                        data.cumulate_points[idx] = 0
                param.set_row_bytes(row, data.encode(param.endian))
                other_rows_mod += 1
                new_total = sum(data.base_points)
                changes.append(
                    RowPatchChange(
                        row_id=row.row_id,
                        reason="移除空掉落(必定掉物品)",
                        matched_items=real_labels[:4],
                        old_total_points=total_points,
                        old_target_points=real_points,
                        new_total_points=new_total,
                        new_target_points=real_points,
                    )
                )

    return covenant_rows_mod, other_rows_mod, skipped_world_pickups, covenant_counts, changes


def inspect_regulation_bytes(encrypted_data: bytes) -> Dict[str, object]:
    """Read-only inspection of a DS3 Data0.bdt file for covenant drop rows."""
    _, decrypted = decrypt_ds3_regulation(encrypted_data, DS3_REGULATION_KEY)
    dcx = decompress_dcx(decrypted)
    padding_mode = detect_padding_mode(decrypted, dcx.total_dcx_size)
    archive = BND4Archive(dcx.payload)
    entry = find_item_lot_entry(archive)
    param = ParamFile(archive.get_entry_data(entry))
    validate_item_lot_param(param)

    covenant_hits: Dict[str, List[Dict[str, object]]] = {covenant_display_name(c): [] for c in COVENANT_ITEMS}
    repeatable_drop_rows = 0

    for row in param.rows:
        data = ItemLotRowData.decode(row.row_id, param.get_row_bytes(row), param.endian)
        total_pts = sum(data.base_points)
        if data.is_repeatable_drop and total_pts > 0:
            has_empty = any(data.is_empty_slot(i) and data.base_points[i] > 0 for i in range(8))
            has_real = any(data.is_real_item_slot(i) and data.base_points[i] > 0 for i in range(8))
            if has_empty and has_real:
                repeatable_drop_rows += 1

        for idx in range(8):
            if data.categories[idx] == CAT_GOODS and data.item_ids[idx] in COVENANT_BY_ID:
                cov = COVENANT_BY_ID[data.item_ids[idx]]
                pt = data.base_points[idx]
                pct = (pt / total_pts * 100.0) if total_pts > 0 else 0.0
                covenant_hits[covenant_display_name(cov)].append(
                    {
                        "row_id": row.row_id,
                        "repeatable": data.is_repeatable_drop and data.slot_flags[idx] <= 0,
                        "base_point": pt,
                        "total_points": total_pts,
                        "chance_pct": round(pct, 2),
                        "qty": data.item_nums[idx],
                    }
                )

    return {
        "entry_name": entry.name,
        "param_type": param.param_type,
        "row_count": param.row_count,
        "row_size": param.row_size,
        "padding_mode": padding_mode,
        "repeatable_drop_rows": repeatable_drop_rows,
        "covenant_hits": covenant_hits,
    }


def patch_regulation_bytes(
    encrypted_data: bytes,
    mode: str = "covenant",
    covenant_keys: Optional[Sequence[str]] = None,
    extra_goods_ids: Optional[Iterable[int]] = None,
    covenant_quantity: Optional[int] = None,
    verify_roundtrip: bool = True,
) -> Tuple[bytes, PatchSummary]:
    """End-to-end Data0.bdt decrypt -> decompress -> patch ItemLotParam -> recompress -> encrypt."""
    iv, decrypted = decrypt_ds3_regulation(encrypted_data, DS3_REGULATION_KEY)
    dcx = decompress_dcx(decrypted)
    padding_mode = detect_padding_mode(decrypted, dcx.total_dcx_size)

    archive = BND4Archive(dcx.payload)
    entry = find_item_lot_entry(archive)
    param = ParamFile(archive.get_entry_data(entry))

    cov_mod, other_mod, skipped_world, cov_counts, changes = patch_item_lot_param(
        param,
        mode=mode,
        covenant_keys=covenant_keys,
        extra_goods_ids=extra_goods_ids,
        covenant_quantity=covenant_quantity,
    )

    archive.replace_entry_data_inplace(entry, param.to_bytes())
    new_dcx = dcx.recompress(archive.to_bytes())
    new_encrypted = encrypt_ds3_regulation(
        new_dcx,
        iv=iv,
        padding_mode=padding_mode,
        key=DS3_REGULATION_KEY,
    )

    if verify_roundtrip:
        _, check_dec = decrypt_ds3_regulation(new_encrypted, DS3_REGULATION_KEY)
        check_dcx = decompress_dcx(check_dec)
        check_bnd = BND4Archive(check_dcx.payload)
        check_entry = find_item_lot_entry(check_bnd)
        check_param = ParamFile(check_bnd.get_entry_data(check_entry))
        validate_item_lot_param(check_param)

    summary = PatchSummary(
        mode=mode,
        total_rows=param.row_count,
        modified_rows=cov_mod + other_mod,
        covenant_rows_modified=cov_mod,
        other_rows_modified=other_mod,
        skipped_world_pickups=skipped_world,
        padding_mode=padding_mode,
        itemlot_entry_name=entry.name,
        itemlot_row_size=param.row_size,
        covenant_counts=cov_counts,
        changes=changes,
    )
    return new_encrypted, summary


def format_patch_report(summary: PatchSummary) -> str:
    """Render a localized human-readable patch report."""
    mode_desc = {
        "covenant": t("lot.mode_covenant"),
        "all": t("lot.mode_all"),
        "all-fair": t("lot.mode_fair"),
    }.get(summary.mode, summary.mode)

    lines = [
        "=" * 72,
        t("lot.title"),
        "=" * 72,
        t("lot.mode", mode=mode_desc),
        t("lot.inner", name=summary.itemlot_entry_name),
        t("lot.rows", rows=summary.total_rows, size=summary.itemlot_row_size),
        t("lot.padding", mode=summary.padding_mode),
        t("lot.modified", n=summary.modified_rows),
        t("lot.cov_rows", n=summary.covenant_rows_modified),
        t("lot.other_rows", n=summary.other_rows_modified),
        t("lot.skipped", n=summary.skipped_world_pickups),
        "",
    ]

    if summary.covenant_counts:
        lines.append(t("lot.cov_stats"))
        for name, count in sorted(summary.covenant_counts.items()):
            lines.append(t("lot.cov_stat_line", name=name, count=count))
        lines.append("")

    covenant_changes = [c for c in summary.changes if c.reason.startswith("誓约")]
    if covenant_changes:
        lines.append(t("lot.cov_detail"))
        for ch in covenant_changes:
            items_str = ", ".join(ch.matched_items)
            qty_str = ""
            if ch.old_qty is not None and ch.new_qty is not None and ch.old_qty != ch.new_qty:
                qty_str = t("lot.qty_change", old=ch.old_qty, new=ch.new_qty)
            lines.append(
                t(
                    "lot.cov_line",
                    id=ch.row_id,
                    items=items_str,
                    chance=ch.old_chance_pct,
                    old=ch.old_target_points,
                    total=ch.old_total_points,
                    new=ch.new_target_points,
                    new_total=ch.new_total_points,
                    qty=qty_str,
                )
            )
        lines.append("")

    other_changes = [c for c in summary.changes if not c.reason.startswith("誓约")]
    if other_changes:
        preview_limit = 60
        lines.append(t("lot.other_detail", total=len(other_changes), shown=min(len(other_changes), preview_limit)))
        for ch in other_changes[:preview_limit]:
            items_str = ", ".join(ch.matched_items)
            lines.append(
                t(
                    "lot.other_line",
                    id=ch.row_id,
                    items=items_str,
                    chance=ch.old_chance_pct,
                )
            )
        if len(other_changes) > preview_limit:
            lines.append(t("lot.omitted", n=len(other_changes) - preview_limit))
        lines.append("")

    lines.append(t("lot.safety"))
    return "\n".join(lines) + "\n"
