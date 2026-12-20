"""Combine save scans and Steam achievements into a guide report."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..i18n import t
from .catalog import (
    ACHIEVEMENTS,
    COLLECTIBLES_BY_CATEGORY,
    AchievementDef,
    Collectible,
    all_trackable_ids,
)
from .localize import collectible_how, collectible_name, report_ng_label, status_desc, status_guide, status_hint, status_name
from .save import CharacterSlot, SaveFile, find_save_files, load_save
from .steam import SteamAchievement, SteamError, find_steam_user_stats_path, load_steam_achievements


CATEGORY_LABELS = {
    "sorcery": "魔法",
    "pyromancy": "咒术",
    "miracle": "奇迹",
    "ring": "戒指",
    "gesture": "肢体动作",
    "upgrade": "强化材料",
}


@dataclass
class CollectibleStatus:
    item: Collectible
    owned: Optional[bool]
    source: str


@dataclass
class AchievementStatus:
    definition: AchievementDef
    steam: Optional[SteamAchievement]
    unlocked: bool
    owned_count: int = 0
    total_count: int = 0
    missing: List[CollectibleStatus] = field(default_factory=list)
    owned: List[CollectibleStatus] = field(default_factory=list)
    hint_zh: str = ""


@dataclass
class GuideReport:
    save_path: Optional[Path]
    character: Optional[CharacterSlot]
    characters: List[CharacterSlot]
    steam_available: bool
    steam_error: str
    achievements: List[AchievementStatus]
    unlocked_count: int
    total_count: int = 43
    steam_stats_path: Optional[Path] = None

    @property
    def ng_label_zh(self) -> str:
        if not self.character:
            return ""
        return report_ng_label(self)

    @property
    def summary_zh(self) -> str:
        name = self.character.name if self.character else t("cli.no_char")
        level = self.character.level if self.character else 0
        ng = f" · {self.ng_label_zh}" if self.character else ""
        return t(
            "cli.summary",
            name=name,
            level=level,
            ng=ng,
            unlocked=self.unlocked_count,
            total=self.total_count,
        )


def _steam_map() -> tuple[Dict[str, SteamAchievement], str]:
    try:
        items = load_steam_achievements()
        return {item.ach_id: item for item in items}, ""
    except SteamError as exc:
        return {}, str(exc)
    except OSError as exc:
        return {}, str(exc)


def _scan_category(slot: Optional[CharacterSlot], category: str) -> List[CollectibleStatus]:
    items = COLLECTIBLES_BY_CATEGORY[category]
    results: List[CollectibleStatus] = []
    owned_ids = slot.owned_ids if slot else set()
    if category == "gesture":
        if slot and slot.gestures_available:
            for item in items:
                owned = item.gesture_slot in slot.owned_gestures
                results.append(CollectibleStatus(item, owned, "存档动作表"))
        else:
            for item in items:
                results.append(CollectibleStatus(item, None, "动作菜单"))
        return results
    for item in items:
        owned = item.item_id in owned_ids
        results.append(CollectibleStatus(item, owned, "存档"))
    return results


def build_report(
    save_path: Optional[Path] = None,
    slot_index: Optional[int] = None,
) -> GuideReport:
    steam_items, steam_error = _steam_map()
    saves = [save_path] if save_path else find_save_files()
    save: Optional[SaveFile] = None
    if saves:
        save = load_save(saves[0], all_trackable_ids())

    characters = save.occupied_slots if save else []
    character: Optional[CharacterSlot] = None
    if characters:
        if slot_index is None:
            character = max(characters, key=lambda c: (c.level, c.play_time_seconds))
        else:
            character = next((c for c in characters if c.index == slot_index), characters[0])

    statuses: List[AchievementStatus] = []
    unlocked_count = 0
    for definition in ACHIEVEMENTS:
        steam = steam_items.get(definition.ach_id)
        unlocked = bool(steam and steam.unlocked)
        if unlocked:
            unlocked_count += 1
        status = AchievementStatus(definition, steam, unlocked)
        if definition.collect_category:
            rows = _scan_category(character, definition.collect_category)
            if definition.collect_category == "gesture":
                status.total_count = len(rows)
                parsed_from_save = any(row.owned is not None for row in rows)
                if parsed_from_save:
                    status.owned = [row for row in rows if row.owned]
                    status.missing = [row for row in rows if not row.owned]
                    status.owned_count = len(status.owned)
                    if unlocked:
                        status.hint_zh = f"Steam 已解锁该成就。当前角色存档已学会 {status.owned_count}/{status.total_count} 种动作。"
                    elif not status.missing:
                        status.hint_zh = "存档动作表已集齐全部 33 种肢体动作，但 Steam 尚未解锁。可在游戏内与任意 NPC 对话或重登角色同步。"
                    else:
                        status.hint_zh = f"已从存档动作表精准识别：当前还差 {len(status.missing)} 种肢体动作。休息营火后会自动刷新。"
                else:
                    status.owned_count = len(rows) if unlocked else 0
                    status.missing = [] if unlocked else rows
                    status.owned = rows if unlocked else []
                    status.hint_zh = (
                        "Steam 已解锁该成就。"
                        if unlocked
                        else "当前未读取到存档动作表。请打开游戏内动作菜单，对照下方清单补齐。"
                    )
            elif definition.collect_category == "upgrade":
                wanted_id = 0x4000085F if definition.ach_id == "ACH15" else 0x4000085D
                rows = [row for row in rows if row.item.item_id == wanted_id]
                status.total_count = len(rows)
                status.owned = [row for row in rows if row.owned]
                status.missing = [] if unlocked else [row for row in rows if not row.owned]
                status.owned_count = len(rows) if unlocked else len(status.owned)
                if unlocked:
                    status.hint_zh = "Steam 已解锁。强化材料用掉后不会留在背包，请以成就状态为准。"
                else:
                    status.hint_zh = "骨片和原素碎片用掉后不会留在背包。请按指引收集并完成强化。"
            else:
                status.owned = [row for row in rows if row.owned]
                status.missing = [row for row in rows if not row.owned]
                status.owned_count = len(status.owned)
                status.total_count = len(rows)
                if unlocked:
                    status.hint_zh = "Steam 已解锁。若列表仍显示缺口，说明物品曾获得但当前不在背包或仓库。"
                elif not status.missing:
                    status.hint_zh = "存档中已集齐，但 Steam 尚未解锁。可把其中一件存入仓库再取回，或重新获得一次。"
                else:
                    status.hint_zh = f"还差 {len(status.missing)} 项。休息营火后刷新，可看到最新背包与仓库。"
        else:
            status.hint_zh = definition.guide_zh
        statuses.append(status)

    return GuideReport(
        save_path=save.path if save else None,
        character=character,
        characters=characters,
        steam_available=bool(steam_items),
        steam_error=steam_error,
        achievements=statuses,
        unlocked_count=unlocked_count,
        steam_stats_path=find_steam_user_stats_path(),
    )


def format_report_text(report: GuideReport, only_missing: bool = True) -> str:
    lines = [
        t("cli.title"),
        report.summary_zh,
        t("cli.save", path=report.save_path or t("cli.save_missing")),
    ]
    if report.steam_error:
        lines.append(t("cli.steam", error=report.steam_error))
    lines.append("")
    for status in report.achievements:
        mark = t("status.unlocked") if status.unlocked else t("status.locked")
        extra = ""
        if status.total_count:
            extra = f"  {status.owned_count}/{status.total_count}"
        if only_missing and status.unlocked and not status.missing:
            continue
        name = status_name(status)
        desc = status_desc(status)
        lines.append(f"[{mark}] {name}{extra}")
        lines.append(f"    {desc}")
        lines.append(f"    {status_hint(status) or status_guide(status)}")
        for row in status.missing:
            cycle = t("cli.cycle", n=row.item.ng_cycle + 1) if row.item.ng_cycle else ""
            lines.append(f"    - {collectible_name(row.item)}{cycle}：{collectible_how(row.item)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
