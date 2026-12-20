"""Pick catalog and Steam strings for the active UI locale."""

from __future__ import annotations

from typing import Any, Optional

from ..i18n import current_locale, t
from .catalog import AchievementDef, Collectible
from .catalog_i18n import ACHIEVEMENT_I18N, COLLECTIBLE_I18N, COVENANT_NAME_KEYS
from .steam import SteamAchievement


COVENANT_KEY_BY_ZH = {
    "暗月之剑": "darkmoon",
    "累积者": "mound",
    "太阳战士": "sunlight",
    "法兰守卫": "watchdog",
    "吞噬神明的守护人": "aldrich",
    "罗莎莉亚的指头": "rosaria",
    "教会之枪（DLC2）": "spear",
    "青教": "way_blue",
    "青之守护者": "sentinels",
}


def collectible_name(item: Collectible, locale_code: Optional[str] = None) -> str:
    loc = locale_code or current_locale()
    extra = COLLECTIBLE_I18N.get(item.item_id, {})
    if loc == "zh-CN":
        return item.name_zh
    if loc == "ja":
        return str(extra.get("name_ja") or item.name_en or item.name_zh)
    return item.name_en or item.name_zh


def collectible_how(item: Collectible, locale_code: Optional[str] = None) -> str:
    loc = locale_code or current_locale()
    extra = COLLECTIBLE_I18N.get(item.item_id, {})
    if loc == "zh-CN":
        return item.how_zh
    if loc == "ja":
        return str(extra.get("how_ja") or extra.get("how_en") or item.how_zh)
    return str(extra.get("how_en") or item.how_zh)


def achievement_name(
    definition: AchievementDef,
    steam: Optional[SteamAchievement] = None,
    locale_code: Optional[str] = None,
) -> str:
    loc = locale_code or current_locale()
    extra = ACHIEVEMENT_I18N.get(definition.ach_id, {})
    if loc == "zh-CN":
        if steam and steam.name_zh:
            return steam.name_zh
        return definition.name_zh
    if loc == "ja":
        if steam and steam.name_ja:
            return steam.name_ja
        return str(extra.get("name_ja") or definition.name_en)
    if steam and steam.name_en:
        return steam.name_en
    return definition.name_en


def achievement_desc(
    definition: AchievementDef,
    steam: Optional[SteamAchievement] = None,
    locale_code: Optional[str] = None,
) -> str:
    loc = locale_code or current_locale()
    extra = ACHIEVEMENT_I18N.get(definition.ach_id, {})
    if loc == "zh-CN":
        if steam and steam.desc_zh:
            return steam.desc_zh
        return definition.desc_zh
    if loc == "ja":
        if steam and steam.desc_ja:
            return steam.desc_ja
        return str(extra.get("desc_ja") or definition.desc_zh)
    if steam and steam.desc_en:
        return steam.desc_en
    return str(extra.get("desc_en") or definition.desc_zh)


def achievement_guide(definition: AchievementDef, locale_code: Optional[str] = None) -> str:
    loc = locale_code or current_locale()
    extra = ACHIEVEMENT_I18N.get(definition.ach_id, {})
    if loc == "zh-CN":
        return definition.guide_zh
    if loc == "ja":
        return str(extra.get("guide_ja") or extra.get("guide_en") or definition.guide_zh)
    return str(extra.get("guide_en") or definition.guide_zh)


def status_name(status: Any, locale_code: Optional[str] = None) -> str:
    return achievement_name(status.definition, status.steam, locale_code)


def status_desc(status: Any, locale_code: Optional[str] = None) -> str:
    return achievement_desc(status.definition, status.steam, locale_code)


def status_guide(status: Any, locale_code: Optional[str] = None) -> str:
    return achievement_guide(status.definition, locale_code)


def status_hint(status: Any, locale_code: Optional[str] = None) -> str:
    loc = locale_code or current_locale()
    hint = status.hint_zh or ""
    definition = status.definition
    if hint == definition.guide_zh or not hint:
        return achievement_guide(definition, loc)
    mapping = {
        "Steam 已解锁该成就。": t("hint.gesture_steam"),
        "当前未读取到存档动作表。请打开游戏内动作菜单，对照下方清单补齐。": t("hint.gesture_no_table"),
        "存档动作表已集齐全部 33 种肢体动作，但 Steam 尚未解锁。可在游戏内与任意 NPC 对话或重登角色同步。": t("hint.gesture_complete"),
        "Steam 已解锁。强化材料用掉后不会留在背包，请以成就状态为准。": t("hint.upgrade_unlocked"),
        "骨片和原素碎片用掉后不会留在背包。请按指引收集并完成强化。": t("hint.upgrade_missing"),
        "Steam 已解锁。若列表仍显示缺口，说明物品曾获得但当前不在背包或仓库。": t("hint.collect_unlocked"),
        "存档中已集齐，但 Steam 尚未解锁。可把其中一件存入仓库再取回，或重新获得一次。": t("hint.collect_complete"),
    }
    if hint in mapping:
        return mapping[hint]
    if hint.startswith("Steam 已解锁该成就。当前角色存档已学会 "):
        return t("hint.gesture_unlocked", owned=status.owned_count, total=status.total_count)
    if hint.startswith("已从存档动作表精准识别：当前还差 "):
        return t("hint.gesture_missing", n=len(status.missing))
    if hint.startswith("还差 ") and hint.endswith(" 项。休息营火后刷新，可看到最新背包与仓库。"):
        return t("hint.collect_missing", n=len(status.missing))
    if loc == "zh-CN":
        return hint
    return achievement_guide(definition, loc)


def category_label(category: Optional[str], locale_code: Optional[str] = None) -> str:
    del locale_code
    if category:
        key = f"cat.{category}"
        text = t(key)
        if text != key:
            return text
    return t("cat.collect")


def covenant_item_name(item: Any, locale_code: Optional[str] = None) -> str:
    loc = locale_code or current_locale()
    key = getattr(item, "key", "")
    if loc == "zh-CN":
        return str(getattr(item, "name_zh", "") or t(f"item.{key}"))
    if loc == "ja":
        return t(f"item.{key}")
    return str(getattr(item, "name_en", "") or t(f"item.{key}"))


def covenant_enemy_hint(item: Any, locale_code: Optional[str] = None) -> str:
    del locale_code
    key = getattr(item, "key", "")
    text = t(f"item.enemy.{key}")
    if text != f"item.enemy.{key}":
        return text
    return str(getattr(item, "enemy_hint_zh", "") or "")


def covenant_name(name_zh: str, locale_code: Optional[str] = None) -> str:
    key = COVENANT_KEY_BY_ZH.get(name_zh) or COVENANT_NAME_KEYS.get(name_zh)
    if not key:
        return name_zh
    loc = locale_code or current_locale()
    if loc == "zh-CN":
        return name_zh
    return t(f"covenant.{key}")


def ng_short(ng_cycle: int) -> str:
    if ng_cycle <= 0:
        return t("ng.1")
    if ng_cycle == 1:
        return t("ng.2")
    if ng_cycle == 2:
        return t("ng.3")
    return t("ng.n", n=ng_cycle + 1)


def ng_badge(ng_cycle: int) -> str:
    return ng_short(ng_cycle)


def report_ng_label(report: Any) -> str:
    if not report.character:
        return ""
    base = ng_short(report.character.ng_cycle)
    if report.character.cleared_current_cycle:
        return t("ng.cleared", base=base)
    return base
