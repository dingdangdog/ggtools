"""Acquisition-method tags for story equipment."""

from __future__ import annotations

import re
from typing import Dict, Iterable, Tuple

from ..guide.localize import ng_short
from ..i18n import t

TAG_ORDER = (
    "starting",
    "pickup",
    "story",
    "drop",
    "drop_chance",
    "drop_guaranteed",
    "shop",
    "quest",
    "transpose",
    "covenant",
    "trade",
    "unobtainable",
    "ng",
)

DROP_SUBTYPES = ("drop_chance", "drop_guaranteed")

# Unique NPCs, invaders, and non-respawning special enemies that drop gear at 100%.
GUARANTEED_DROP_IDS = frozenset(
    {
        2140000,  # Irithyll Straight Sword, Undead Settlement Outrider Knight
        2210000,  # Barbed Straight Sword, Longfinger Kirk
        2230000,  # Anri's Straight Sword
        2240000,  # Onyx Blade, Sir Vilhelm
        3030000,  # Ricard's Rapier, summoned swordsman
        3050000,  # Irithyll Rapier, Lothric Castle Outrider Knight
        4100000,  # Crescent Moon Sword, Leonhard
        5000000,  # Uchigatana, Sword Master
        5050000,  # Darkdrift, Yuria
        6080000,  # Murakumo, Alva
        6330000,  # Drakeblood Greatsword, summoned knight
        6350000,  # Fume Ultra Greatsword, Tsorig
        7080000,  # Dragonslayer's Axe, Creighton
        7130000,  # Eleonora, unique Pus of Man
        8220000,  # Heysel Pick
        8260000,  # Dragon Tooth, Havel
        8290000,  # Morne's Great Hammer, Eygon
        8320000,  # Ledo's Great Hammer
        9260000,  # Crucifix of the Mad King, Shira
        11020000,  # Manikin Claws, Pale Shade
        13070000,  # Heretic's Staff, Corvian Storyteller
        13140000,  # Caitha's Chime, Irina
        13160000,  # Court Sorcerer's Staff, Grand Archives mage
        14150000,  # Pharis's Black Bow, Elder Ghru
        16090000,  # Onikiri and Ubadachi, Gotthard
        16140000,  # Valorheart, Gravetender
        20150000,  # Havel's Greatshield
        20250000,  # Llewellyn Shield, Horace
        21130000,  # Spiked Shield, Kirk
        21190000,  # Spider Shield, Hodrick
        21220000,  # Golden Wing Crest Shield, Albert
        22050000,  # Moaning Shield, Eygon
        22080000,  # Black Iron Greatshield, Tsorig
        23500000,  # Xanthous Crown, Heysel
        25000000,  # Silver Mask, Leonhard
        26500000,  # Master's Blindfold path mentions killing Cornyx
        26501000,  # Cornyx's Garb
        26502000,  # Cornyx's Wrap
        26503000,  # Cornyx's Skirt
        53000000,  # Outrider Knight Helm
        53001000,  # Outrider Knight Armor
        53002000,  # Outrider Knight Gauntlets
        53003000,  # Outrider Knight Leggings
        67500000,  # Dragonslayer Helm, Dreg Heap Dragonslayer Armour
        67501000,  # Dragonslayer Armor
        67502000,  # Dragonslayer Gauntlets
        67503000,  # Dragonslayer Leggings
        76000000,  # Pharis's Hat, Elder Ghru
        76501000,  # Master's Attire
        76502000,  # Master's Gloves
        76503000,  # Loincloth
        84500000,  # Blindfold Mask, Moaning Knight
        20100,  # Bloodbite Ring, giant rat
        20160,  # Priestess Ring, shrine handmaid
        20193,  # Wolf Ring +3, Daughter of Crystal Kriemhild
        20240,  # Great Swamp Ring, giant crab
        20270,  # Lingering Dragoncrest Ring, giant crab
        20320,  # Deep Ring, unique deacon
        20370,  # Hawk Ring, giant
        20430,  # Skull Ring, Ludleth
        20620,  # Aldrich's Ruby, Deep Accursed
        20630,  # Aldrich's Sapphire, Deep Accursed
        20720,  # Horsehoof Ring, Patches
        20750,  # Pontiff's Right Eye, Sulyvahn's Beast
    }
)

# Mixed armor sets share one how-text, so piece tags are listed explicitly.
PIECE_TAGS: Dict[int, Tuple[str, ...]] = {
    23000000: ("shop",),
    23001000: ("shop",),
    23002000: ("starting", "shop"),
    23003000: ("starting", "shop"),
    23500000: ("drop",),
    23501000: ("shop",),
    23502000: ("shop",),
    23503000: ("shop",),
    25000000: ("drop",),
    25001000: ("shop",),
    25002000: ("shop",),
    25003000: ("shop",),
    26500000: ("pickup", "drop"),
    26501000: ("quest", "story", "drop"),
    26502000: ("quest", "story", "drop"),
    26503000: ("quest", "story", "drop"),
    40000000: ("drop",),
    40001000: ("drop",),
    40003000: ("drop",),
    48500000: ("unobtainable",),
    48501000: ("drop",),
    59500000: ("unobtainable",),
    76000000: ("drop",),
    76001000: ("starting", "shop"),
    76002000: ("starting", "shop"),
    76003000: ("starting", "shop"),
    53000000: ("drop",),
    53001000: ("drop",),
    53002000: ("drop",),
    53003000: ("drop",),
    76500000: ("pickup",),
    76501000: ("drop",),
    76502000: ("drop",),
    76503000: ("drop",),
    78001000: ("shop",),
    78002000: ("shop",),
    78003000: ("shop",),
    83000000: ("shop",),
    83001000: ("shop",),
    83002000: ("shop",),
    83003000: ("shop",),
    86000000: ("trade",),
    86001000: ("pickup",),
    86002000: ("pickup",),
    86003000: ("pickup",),
}

ITEM_TAGS: Dict[int, Tuple[str, ...]] = {
    2180000: ("quest",),
    3010000: ("starting", "pickup", "quest"),
    5050000: ("drop", "quest", "story"),
    6270000: ("transpose",),
    6370000: ("pickup",),
    7080000: ("drop", "quest"),
    7120000: ("transpose",),
    11020000: ("drop", "quest"),
    11030000: ("transpose",),
    1140000: ("pickup",),
    9230000: ("pickup",),
    8310000: ("pickup",),
    14180000: ("pickup",),
    16070000: ("story",),
    21160000: ("trade",),
    21210000: ("quest", "story"),
    21270000: ("trade",),
    21290000: ("story",),
    1020000: ("shop",),
    20560: ("shop",),
    20030: ("pickup",),
    20193: ("drop",),
    20430: ("pickup", "drop"),
    20600: ("pickup",),
    21000: ("quest", "pickup"),
    20180: ("quest",),
    20290: ("quest",),
    20420: ("quest",),
    20590: ("quest",),
    20610: ("quest",),
    25500000: ("quest", "story"),
    25501000: ("quest", "story"),
    25502000: ("quest", "story"),
    25503000: ("quest", "story"),
    26000000: ("quest", "story"),
    26001000: ("quest", "story"),
    26002000: ("quest", "story"),
    26003000: ("quest", "story"),
    27500000: ("shop", "quest", "story"),
    27501000: ("shop", "quest", "story"),
    27502000: ("shop", "quest", "story"),
    27503000: ("shop", "quest", "story"),
}

_DROP_EN = re.compile(r"\b(dropped by|also dropped|rare drop|drops it|can also drop|also drops)\b")
_GUARD_CLEAR = re.compile(r"击败[^。]{0,16}(骑士|幽魂|守卫|看守)")


def _ordered(tags: Iterable[str]) -> Tuple[str, ...]:
    present = set(tags)
    return tuple(tag for tag in TAG_ORDER if tag in present)


def classify_how(how_zh: str, how_en: str) -> Tuple[str, ...]:
    zh = how_zh or ""
    en = (how_en or "").lower()
    tags = []

    if "无法通过正常途径" in zh or "cannot be obtained" in en:
        return ("unobtainable",)

    if any(key in zh for key in ("初始", "出生陪葬", "副葬品")) or any(
        key in en for key in ("starting", "burial gift")
    ):
        tags.append("starting")

    transposed = any(key in zh for key in ("炼成", "合成")) or any(
        key in en for key in ("transpose", "combine")
    )
    if ("掉落" in zh or "低概率" in zh or _DROP_EN.search(en)) and not (
        transposed and "掉落" not in zh
    ):
        tags.append("drop")

    if any(key in zh for key in ("购买", "出售")) or any(
        key in en for key in ("sold by", "buy ", "purchase")
    ):
        tags.append("shop")

    if transposed:
        tags.append("transpose")

    if any(key in zh for key in ("誓约等级", "誓约报酬", "上交")) or any(
        key in en for key in ("covenant rank", "covenant reward", "offer ")
    ):
        tags.append("covenant")

    if "交换" in zh or any(
        key in en for key in ("trade ", "trade a", "trade an", "with the crow", "crow nest")
    ):
        tags.append("trade")

    quest = False
    if any(key in zh for key in ("支线", "赠送", "婚礼", "篡火")):
        quest = True
    if "交给" in zh and "鲁道斯" not in zh:
        quest = True
    if "对话" in zh and any(key in zh for key in ("获得", "对话", "回祭祀场")):
        quest = True
    if "召唤" in zh and "存活" in zh:
        quest = True
    if "交给鲁道斯" in zh:
        quest = "支线" in zh
    if quest:
        tags.append("quest")

    story = False
    if any(key in zh for key in ("会出现", "套装出现", "坐下一次", "遗体上出现")):
        story = True
    if (
        re.search(r"击败.{0,24}后", zh)
        and any(key in zh for key in ("拾取", "出现", "场地", "遗体"))
        and "掉落" not in zh
        and "购买" not in zh
        and not _GUARD_CLEAR.search(zh)
    ):
        story = True
    if re.search(r"完成.{0,16}后", zh) and any(key in zh for key in ("拾取", "拾回")):
        story = True
    if story:
        tags.append("story")

    if "story" not in tags and "trade" not in tags:
        pickup_zh = (
            "拾取",
            "拾回",
            "遗体",
            "宝箱",
            "拟态",
            "尸体",
            "调查",
            "幻影墙",
            "宝箱怪",
        )
        pickup_en = (
            "corpse",
            "chest",
            "mimic",
            "pickup",
            "loot",
            "pick it",
            "pick up",
            "examine",
        )
        loot_zh = zh.replace("拾取残留品", "")
        if "shop" in tags:
            loot_zh = re.sub(r"拾取[^。]{0,24}后", "", loot_zh)
        if any(key in loot_zh for key in pickup_zh) or any(key in en for key in pickup_en):
            tags.append("pickup")

    if not tags:
        tags.append("pickup")
    return _ordered(tags)


def required_ng_cycle(how_zh: str = "", how_en: str = "", how_ja: str = "") -> int:
    """Return the earliest journey index that can obtain the item. 0 = first cycle."""
    zh = how_zh or ""
    en = how_en or ""
    en_lower = en.lower()
    ja = how_ja or ""

    if zh.startswith("三周目") or en.startswith("NG++") or ja.startswith("3周目"):
        return 2
    if (
        zh.startswith("二周目")
        or "至少两个周目" in zh
        or en.startswith("NG+")
        or "at least two cycles" in en_lower
        or ja.startswith("2周目")
        or "最低でも2周" in ja
    ):
        return 1
    return 0


def gear_tag_label(tag: str, ng_cycle: int = 0) -> str:
    if tag == "ng":
        return ng_short(ng_cycle) if ng_cycle > 0 else t("gear.tag_ng")
    return t(f"gear.tag_{tag}")


def drop_subtype(item_id: int) -> str:
    return "drop_guaranteed" if item_id in GUARANTEED_DROP_IDS else "drop_chance"


def gear_display_tags(tags: Iterable[str]) -> Tuple[str, ...]:
    present = tuple(tags)
    if any(tag in present for tag in DROP_SUBTYPES):
        return tuple(tag for tag in present if tag != "drop")
    return present


def gear_display_labels(tags: Iterable[str], ng_cycle: int = 0) -> Tuple[str, ...]:
    return tuple(gear_tag_label(tag, ng_cycle) for tag in gear_display_tags(tags))


def gear_tags(
    item_id: int,
    category: str,
    how_zh: str = "",
    how_en: str = "",
    how_ja: str = "",
    ng_cycle: int = 0,
) -> Tuple[str, ...]:
    if item_id in PIECE_TAGS:
        tags = PIECE_TAGS[item_id]
    elif item_id in ITEM_TAGS:
        tags = ITEM_TAGS[item_id]
    else:
        tags = classify_how(how_zh, how_en)
    cycle = ng_cycle or required_ng_cycle(how_zh, how_en, how_ja)
    if "drop" in tags:
        subtype = drop_subtype(item_id)
        if subtype not in tags:
            tags_list = list(tags)
            tags_list.insert(tags_list.index("drop") + 1, subtype)
            tags = tuple(tags_list)
    if cycle > 0 and "ng" not in tags:
        return _ordered((*tags, "ng"))
    return tags
