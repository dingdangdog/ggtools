"""Backend controller and JS-bridge API for the WebView2 DS3 Achievement Toolbox."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import subprocess
from typing import Callable, Dict, List, Optional, Sequence

from .. import __version__
from ..covenant_link import (
    analyze_covenant_needs,
    is_covenant_related_achievement,
    link_for_item,
    recommended_covenant_keys,
)
from ..drop.item_lot import COVENANT_ITEMS
from ..drop.locate import find_ds3_data0_candidates
from ..drop.service import (
    DropModError,
    generate_mod,
    get_backup_status,
    inspect_data0,
    install_generated_mod,
    parse_extra_goods,
    resolve_input_path,
    restore_original_data0,
)
from ..guide.tracker import AchievementStatus, GuideReport, build_report
from ..paths import output_dir
from ..save_backup import SaveBackupManager
from .theme import COLLECTIBLE_CHIPS, display_desc, display_name, ng_badge_text
from .win32_overlay import (
    configure_ds3_borderless_graphics_xml,
    get_ds3_window_status,
    get_monitor_bounds,
    read_graphics_config,
    toggle_ds3_borderless,
)


WEB_ALPHAS = (1.0, 0.94, 0.86)


# Rich metadata for each farmable covenant offering shown in the redesigned Drop Rate studio
COVENANT_UI_META: Dict[str, Dict[str, str]] = {
    "concord": {
        "covenant_name": "暗月之剑",
        "category": "miracle",
        "icon": "assets/icon_spell.webp",
        "summary_hint": "亚诺尔隆德银骑士 · 奇迹/戒指成就需 30 个",
        "route": (
            "传送至「亚诺尔隆德」营火，沿正面阶梯向上依次击杀 2 名红眼银骑士（枪/剑）后返回营火重置；"
            "若不开必掉，建议佩戴贪欲者烙印、结晶老者刺剑与金蛇戒指+3。"
        ),
    },
    "shackle": {
        "covenant_name": "累积者",
        "category": "ring",
        "icon": "assets/icon_covenant.webp",
        "summary_hint": "卡萨斯地下墓地骷髅剑士 · 咒术成就需 30 个",
        "route": (
            "传送至「卡萨斯地下墓地」营火，向右侧通道滚动躲过滚动骨球，进入岔道击杀 2 名红眼卡萨斯大剑骷髅后返回坐火重置。"
        ),
    },
    "sunlight": {
        "covenant_name": "太阳战士",
        "category": "miracle",
        "icon": "assets/icon_crown.webp",
        "summary_hint": "洛斯里克城骑士 · 奇迹成就需 30 个",
        "route": (
            "传送至「洛斯里克城」营火，转身出门即可迅速背刺/击杀 1 名红眼洛斯里克骑士，紧邻营火单轮仅需约 10 秒。"
        ),
    },
    "swordgrass": {
        "covenant_name": "法兰守卫",
        "category": "ring",
        "icon": "assets/icon_ring.webp",
        "summary_hint": "城塞迹咕噜敌人 · 戒指成就需 30 个",
        "route": (
            "传送至「城塞迹」营火，出门转身即有 3 名背对营火的咕噜站在石桥上，用范围攻击一次清完后立刻坐火重置，效率极高。"
        ),
    },
    "dregs": {
        "covenant_name": "吞噬神明的守护人",
        "category": "miracle",
        "icon": "assets/icon_spell.webp",
        "summary_hint": "教宗沙力万后院主教 · 魔法成就需 10 个",
        "route": (
            "传送至「吞噬神明的艾尔德利奇」或「教宗沙力万」营火，清理高台与后院区域的多名幽邃蓝衣主教，顺路可刷取灵魂。"
        ),
    },
    "tongue": {
        "covenant_name": "罗莎莉亚的指头",
        "category": "ring",
        "icon": "assets/icon_covenant.webp",
        "summary_hint": "法兰要塞外围吸魂鬼 · 戒指/动作成就需 10 个",
        "route": (
            "传送至「法兰要塞外围」营火，沿林间大道前行击杀 2 名正在与咕噜混战的吸魂鬼（Darkwraith），同时有概率掉落狼血剑草。"
        ),
    },
    "ornament": {
        "covenant_name": "教会之枪（DLC2）",
        "category": "dlc",
        "icon": "assets/icon_knight.webp",
        "summary_hint": "环印城环印骑士 · DLC2 可选（不计入全成就）",
        "route": (
            "传送至「环印城市街」或「菲莉亚诺尔教会」附近营火，击杀环印骑士即可获得费莲诺尔枪饰。本项不计入本体 43 项全成就。"
        ),
    },
}


def icon_for_achievement(ach_id: str, collect_category: Optional[str]) -> str:
    """Map each DS3 achievement to an evocative dark-fantasy icon asset."""
    if ach_id in ("ACH00", "ACH13"):
        return "assets/icon_ring.webp"
    if ach_id in ("ACH01", "ACH02", "ACH03", "ACH15", "ACH41", "ACH42"):
        return "assets/icon_bonfire.webp"
    if ach_id == "ACH16":
        return "assets/icon_estus.webp"
    if ach_id in ("ACH08", "ACH09"):
        return "assets/icon_anvil.webp"
    if collect_category in ("sorcery", "pyromancy", "miracle"):
        return "assets/icon_spell.webp"
    if ach_id == "ACH14":
        return "assets/icon_covenant.webp"
    if ach_id in ("ACH17", "ACH18", "ACH19", "ACH20", "ACH21", "ACH22", "ACH23", "ACH24"):
        return "assets/icon_covenant.webp"
    if ach_id in ("ACH04", "ACH05", "ACH06", "ACH07", "ACH32", "ACH36", "ACH37", "ACH40"):
        return "assets/icon_crown.webp"
    return "assets/icon_knight.webp"


def _ng_short(ng_cycle: int) -> str:
    return {0: "一周目", 1: "二周目", 2: "三周目"}.get(ng_cycle, f"第{ng_cycle + 1}周目")


def _open_in_explorer(path: Path, *, select_file: bool = False) -> None:
    if os.name != "nt":
        return
    if select_file and path.is_file():
        subprocess.Popen(["explorer", "/select,", str(path)])
    else:
        target = path if path.is_dir() else path.parent
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(str(target))  # type: ignore[attr-defined]


class ToolboxController:
    """Stateful backend service exposed to WebView2 JS via pywebview.api."""

    def __init__(
        self,
        *,
        initial_tab: str = "overview",
        prefilled_data0: Optional[Path] = None,
        backup_root: Optional[Path] = None,
        on_report_updated: Optional[Callable[[Optional[GuideReport], Optional[str]], None]] = None,
        on_prefs_changed: Optional[Callable[[], None]] = None,
        on_switch_mini: Optional[Callable[[], None]] = None,
        on_window_action: Optional[Callable[[str], None]] = None,
        on_browse_data0: Optional[Callable[[], Optional[str]]] = None,
        on_browse_save: Optional[Callable[[], Optional[str]]] = None,
        on_browse_backup_dir: Optional[Callable[[], Optional[str]]] = None,
    ) -> None:
        self.initial_tab = initial_tab
        self.report: Optional[GuideReport] = None
        self.slot_index: Optional[int] = None
        self.explicit_pinned_id: Optional[str] = None
        self.data0_path: str = ""
        self.custom_save_path: Optional[Path] = None
        self.preview_snapshot_id: Optional[str] = None
        self.preview_snapshot_name: str = ""

        # Read-only local save backup manager
        self.save_backups = SaveBackupManager(state_root=backup_root)

        # Window & overlay preferences
        self.topmost: bool = False
        self.alpha_index: int = 0
        self.dock_side: str = "right"
        self.mini_click_through: bool = True

        self._on_report_updated = on_report_updated
        self._on_prefs_changed = on_prefs_changed
        self._on_switch_mini = on_switch_mini
        self._on_window_action = on_window_action
        self._on_browse_data0 = on_browse_data0
        self._on_browse_save = on_browse_save
        self._on_browse_backup_dir = on_browse_backup_dir

        if prefilled_data0 and prefilled_data0.is_file():
            self.data0_path = str(prefilled_data0)
        else:
            candidates = find_ds3_data0_candidates()
            if candidates:
                self.data0_path = str(candidates[0])

        self.refresh(user_initiated=False)
        self._maybe_run_startup_backup()

    def _maybe_run_startup_backup(self) -> None:
        if not self.report or not self.report.save_path or self.preview_snapshot_id:
            return
        try:
            self.save_backups.ensure_startup_snapshot(
                self.report.save_path,
                character_name=self.report.character.name if self.report.character else "",
                character_level=self.report.character.level if self.report.character else 0,
                ng_label=self.report.ng_label_zh if self.report.character else "",
                unlocked_count=self.report.unlocked_count,
                total_count=self.report.total_count,
            )
        except OSError:
            pass

    # ── Core Achievement / Pin Resolution ───────────────────────────────────
    def resolve_pinned_id(self) -> Optional[str]:
        if not self.report or not self.report.achievements:
            return None
        if self.explicit_pinned_id:
            if any(a.definition.ach_id == self.explicit_pinned_id for a in self.report.achievements):
                return self.explicit_pinned_id
        for ach in self.report.achievements:
            if not ach.unlocked and ach.total_count > 0:
                return ach.definition.ach_id
        for ach in self.report.achievements:
            if not ach.unlocked:
                return ach.definition.ach_id
        return self.report.achievements[-1].definition.ach_id

    def cycle_pinned(self, step: int) -> Optional[str]:
        if not self.report:
            return None
        unfinished = [a.definition.ach_id for a in self.report.achievements if not a.unlocked]
        pool = unfinished or [a.definition.ach_id for a in self.report.achievements]
        if not pool:
            return None
        cur = self.resolve_pinned_id()
        idx = pool.index(cur) if cur in pool else 0
        nxt = pool[(idx + step) % len(pool)]
        self.explicit_pinned_id = nxt
        self._notify_report_updated()
        return nxt

    def _notify_report_updated(self) -> None:
        if self._on_report_updated:
            try:
                self._on_report_updated(self.report, self.resolve_pinned_id())
            except Exception:
                pass

    def _notify_prefs_changed(self) -> None:
        if self._on_prefs_changed:
            try:
                self._on_prefs_changed()
            except Exception:
                pass

    # ── Serialization ───────────────────────────────────────────────────────
    def _serialize_overlay(self) -> Dict[str, object]:
        st, _ = get_ds3_window_status()
        mon, _ = get_monitor_bounds()
        mw, mh = mon[2] - mon[0], mon[3] - mon[1]
        cfg = read_graphics_config()

        st_map = {
            "not_running": ("游戏未运行", "《黑暗之魂 3》当前未运行", ""),
            "exclusive_fullscreen": (
                "独占全屏警告",
                "检测到 DX11 独占全屏 —— 系统正在屏蔽外部浮窗！",
                "danger",
            ),
            "windowed": (
                "窗口模式",
                "检测到窗口模式 —— 进入游戏标题画面后可点击下方切换无边框全屏",
                "warn",
            ),
            "borderless": (
                "无边框全屏就绪",
                "已处于无边框全屏 —— 悬浮窗与穿透 HUD 可稳定置顶",
                "ok",
            ),
        }
        short_label, full_text, level = st_map.get(st, ("未知状态", "未知状态", ""))
        if cfg:
            cfg_line = f"显示配置文件：{cfg['screen_mode']}（窗口 {cfg['win_w']}×{cfg['win_h']}） · 本机显示器：{mw}×{mh}"
        else:
            cfg_line = f"本机显示器：{mw}×{mh}（未找到 GraphicsConfig.xml，请先运行过一次游戏）"

        return {
            "status": st,
            "status_short": short_label,
            "status_text": full_text,
            "status_level": level,
            "config_line": cfg_line,
            "game_running": st != "not_running",
        }

    def _serialize_backup(self) -> Dict[str, str]:
        bk = get_backup_status()
        if bk.has_backup:
            tag = "含旧版原版备份 ✓" if bk.is_legacy else "已存在原版备份 ✓"
            if bk.installed_at:
                tag = f"已备份 · {bk.installed_at}"
            return {"text": tag, "level": "ok"}
        return {"text": "尚未生成原版备份（安装时会自动备份）", "level": "warn"}

    def _serialize_save_info(self) -> Dict[str, object]:
        save_path = self.report.save_path if self.report else None
        if save_path and save_path.is_file():
            try:
                stat = save_path.stat()
                size_mb = round(stat.st_size / (1024 * 1024), 1)
                mtime_str = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                size_mb = 0.0
                mtime_str = ""
            folder_id = save_path.parent.name
            return {
                "detected": True,
                "file_name": save_path.name,
                "path": str(save_path),
                "steam_folder_id": folder_id,
                "size_mb": size_mb,
                "mtime_str": mtime_str,
                "is_custom_path": self.custom_save_path is not None and self.preview_snapshot_id is None,
                "preview_snapshot_id": self.preview_snapshot_id or "",
                "preview_snapshot_name": self.preview_snapshot_name or "",
            }
        return {
            "detected": False,
            "file_name": "",
            "path": str(self.custom_save_path) if self.custom_save_path else "",
            "steam_folder_id": "",
            "size_mb": 0.0,
            "mtime_str": "",
            "is_custom_path": self.custom_save_path is not None,
            "preview_snapshot_id": self.preview_snapshot_id or "",
            "preview_snapshot_name": self.preview_snapshot_name or "",
        }

    def _serialize_save_backups(self) -> Dict[str, object]:
        cfg = self.save_backups.config
        snaps = [s.to_dict() for s in self.save_backups.list_snapshots()]
        return {
            "backup_dir": str(self.save_backups.backup_dir),
            "auto_backup_on_startup": cfg.auto_backup_on_startup,
            "lock_while_game_running": cfg.lock_while_game_running,
            "snapshots": snaps,
        }

    def _serialize_achievement(self, st: AchievementStatus) -> Dict[str, object]:
        ach_id = st.definition.ach_id
        missing_rows = []
        cov_keys: List[str] = []
        for item_st in st.missing:
            link = link_for_item(item_st.item.item_id)
            if link and link.covenant_key not in cov_keys:
                cov_keys.append(link.covenant_key)
            missing_rows.append(
                {
                    "item_id": item_st.item.item_id,
                    "name": item_st.item.name_zh,
                    "name_en": item_st.item.name_en,
                    "how": item_st.item.how_zh,
                    "ng_cycle": item_st.item.ng_cycle,
                    "ng_label": ng_badge_text(item_st.item.ng_cycle),
                    "covenant_key": link.covenant_key if link else "",
                    "covenant_name": link.covenant_name_zh if link else "",
                }
            )
        owned_rows = [
            {
                "item_id": item_st.item.item_id,
                "name": item_st.item.name_zh,
                "name_en": item_st.item.name_en,
            }
            for item_st in st.owned
        ]
        return {
            "ach_id": ach_id,
            "name": display_name(st),
            "name_en": st.definition.name_en,
            "desc": display_desc(st),
            "guide": st.definition.guide_zh,
            "hint": st.hint_zh,
            "unlocked": bool(st.unlocked),
            "collect_category": st.definition.collect_category,
            "owned_count": st.owned_count,
            "total_count": st.total_count,
            "missing": missing_rows,
            "owned": owned_rows,
            "missing_covenant_keys": cov_keys,
            "is_covenant_related": is_covenant_related_achievement(ach_id),
            "icon": icon_for_achievement(ach_id, st.definition.collect_category),
        }

    def build_state_payload(self) -> Dict[str, object]:
        report = self.report
        total = report.total_count if report else 43
        unlocked = report.unlocked_count if report else 0
        remaining = max(0, total - unlocked)
        percent = (unlocked / max(1, total)) * 100.0

        character = None
        characters = []
        if report:
            if report.character:
                character = {
                    "slot_index": report.character.index,
                    "name": report.character.name,
                    "level": report.character.level,
                    "ng_cycle": report.character.ng_cycle,
                    "ng_short": _ng_short(report.character.ng_cycle),
                    "ng_label": report.ng_label_zh,
                }
            for c in report.characters:
                characters.append(
                    {
                        "slot_index": c.index,
                        "name": c.name,
                        "level": c.level,
                        "ng_cycle": c.ng_cycle,
                        "ng_short": _ng_short(c.ng_cycle),
                    }
                )

        achievements = [self._serialize_achievement(a) for a in (report.achievements if report else [])]
        by_id = {a["ach_id"]: a for a in achievements}
        collectible_chips = []
        for aid, short_label in COLLECTIBLE_CHIPS:
            st = by_id.get(aid)
            if not st:
                continue
            owned_c = int(st["owned_count"])
            total_c = int(st["total_count"])
            done = bool(st["unlocked"]) or (total_c > 0 and len(st["missing"]) == 0)
            collectible_chips.append(
                {
                    "ach_id": aid,
                    "label": short_label,
                    "owned": owned_c,
                    "total": total_c,
                    "done": done,
                }
            )

        needs = analyze_covenant_needs(report)
        recommended = recommended_covenant_keys(report)
        covenants = []
        for cov in COVENANT_ITEMS:
            need = needs.get(cov.key)
            meta = COVENANT_UI_META.get(cov.key, {})
            missing_rewards = [r.reward_name_zh for r in (need.missing_rewards if need else [])]
            covenants.append(
                {
                    "key": cov.key,
                    "item_id": cov.item_id,
                    "name_zh": cov.name_zh,
                    "name_en": cov.name_en,
                    "covenant_name": meta.get("covenant_name", cov.name_zh),
                    "category": meta.get("category", "ring"),
                    "icon": meta.get("icon", "assets/icon_covenant.webp"),
                    "summary_hint": meta.get("summary_hint", cov.enemy_hint_zh),
                    "route": meta.get("route", cov.enemy_hint_zh),
                    "enemy_hint": cov.enemy_hint_zh,
                    "needed": bool(need and need.needed_for_achievement),
                    "required_count": need.required_count if need else 0,
                    "missing_rewards": missing_rewards,
                    "is_dlc_only": bool(need and need.is_dlc_only),
                    "badge_text": need.badge_text if need else "",
                }
            )

        return {
            "version": __version__,
            "initial_tab": self.initial_tab,
            "stats": {
                "unlocked": unlocked,
                "total": total,
                "remaining": remaining,
                "percent": round(percent, 1),
            },
            "character": character,
            "characters": characters,
            "steam_available": bool(report and report.steam_available),
            "steam_error": report.steam_error if report else "",
            "pinned_ach_id": self.resolve_pinned_id(),
            "explicit_pinned_id": self.explicit_pinned_id,
            "achievements": achievements,
            "collectible_chips": collectible_chips,
            "covenants": covenants,
            "recommended_covenants": recommended,
            "drop": {
                "data0_path": self.data0_path,
                "backup": self._serialize_backup(),
            },
            "save_info": self._serialize_save_info(),
            "save_backup": self._serialize_save_backups(),
            "overlay": self._serialize_overlay(),
            "prefs": {
                "topmost": self.topmost,
                "alpha": WEB_ALPHAS[self.alpha_index],
                "dock_side": self.dock_side,
                "mini_click_through": self.mini_click_through,
            },
            "paths": {
                "save_path": str(report.save_path) if (report and report.save_path) else "",
                "steam_stats_path": str(report.steam_stats_path) if (report and report.steam_stats_path) else "",
                "output_dir": str(output_dir()),
            },
        }

    # ── JS API Methods ──────────────────────────────────────────────────────
    def get_state(self) -> Dict[str, object]:
        return self.build_state_payload()

    def refresh(self, user_initiated: bool = True) -> Dict[str, object]:
        _ = user_initiated
        save_arg = self.custom_save_path if (self.custom_save_path and self.custom_save_path.is_file()) else None
        self.report = build_report(save_path=save_arg, slot_index=self.slot_index)
        if self.report and self.report.character:
            self.slot_index = self.report.character.index
        self._notify_report_updated()
        return self.build_state_payload()

    def select_slot(self, slot_index: int) -> Dict[str, object]:
        self.slot_index = int(slot_index)
        return self.refresh(user_initiated=True)

    def toggle_pin(self, ach_id: str) -> Dict[str, object]:
        if self.explicit_pinned_id == ach_id:
            self.explicit_pinned_id = None
        else:
            self.explicit_pinned_id = ach_id
        self._notify_report_updated()
        return self.build_state_payload()

    # ── Read-only Save Detection & Backup API ───────────────────────────────
    def browse_save_file(self) -> Dict[str, object]:
        if not self._on_browse_save:
            return {"ok": False, "message": "当前运行环境不支持文件选择框。"}
        chosen = self._on_browse_save()
        if not chosen:
            return {"ok": False, "message": ""}
        p = Path(chosen)
        if not p.is_file():
            return {"ok": False, "message": "所选存档文件不存在。"}
        self.custom_save_path = p
        self.preview_snapshot_id = None
        self.preview_snapshot_name = ""
        self.slot_index = None
        try:
            state = self.refresh(user_initiated=True)
            return {"ok": True, "message": f"已只读加载存档：{p.name}", "state": state}
        except Exception as exc:
            self.custom_save_path = None
            state = self.refresh(user_initiated=False)
            return {"ok": False, "message": f"存档解析失败：{exc}", "state": state}

    def reset_save_path(self) -> Dict[str, object]:
        self.custom_save_path = None
        self.preview_snapshot_id = None
        self.preview_snapshot_name = ""
        self.slot_index = None
        state = self.refresh(user_initiated=True)
        return {"ok": True, "message": "已重新自动扫描本地游戏存档", "state": state}

    def open_save_dir(self) -> Dict[str, object]:
        save_path = self.report.save_path if self.report else None
        if not save_path or not save_path.exists():
            return {"ok": False, "message": "尚未检测到有效游戏存档目录。"}
        try:
            _open_in_explorer(save_path, select_file=save_path.is_file())
            return {"ok": True, "message": "已打开游戏存档目录"}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def browse_backup_dir(self) -> Dict[str, object]:
        if not self._on_browse_backup_dir:
            return {"ok": False, "message": "当前运行环境不支持目录选择框。"}
        chosen = self._on_browse_backup_dir()
        if not chosen:
            return {"ok": False, "message": ""}
        try:
            new_dir = self.save_backups.set_backup_dir(Path(chosen))
            return {
                "ok": True,
                "message": f"已切换备份存放目录：{new_dir}",
                "state": self.build_state_payload(),
            }
        except OSError as exc:
            return {"ok": False, "message": f"设置目录失败：{exc}"}

    def open_backup_dir(self) -> Dict[str, object]:
        try:
            _open_in_explorer(self.save_backups.backup_dir, select_file=False)
            return {"ok": True, "message": "已打开本地备份目录"}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def create_save_backup(self, name: str = "") -> Dict[str, object]:
        source = self.report.save_path if self.report else None
        if not source or not source.is_file():
            return {"ok": False, "message": "未检测到有效存档文件，无法创建备份。"}
        try:
            snap = self.save_backups.create_snapshot(
                source,
                name=name,
                is_auto=False,
                character_name=self.report.character.name if (self.report and self.report.character) else "",
                character_level=self.report.character.level if (self.report and self.report.character) else 0,
                ng_label=self.report.ng_label_zh if (self.report and self.report.character) else "",
                unlocked_count=self.report.unlocked_count if self.report else 0,
                total_count=self.report.total_count if self.report else 43,
            )
            return {
                "ok": True,
                "message": f"已创建只读快照「{snap.name}」",
                "snapshot_id": snap.snapshot_id,
                "state": self.build_state_payload(),
            }
        except OSError as exc:
            return {"ok": False, "message": f"备份失败：{exc}"}

    def rename_save_backup(self, snapshot_id: str, new_name: str) -> Dict[str, object]:
        updated = self.save_backups.rename_snapshot(snapshot_id, new_name)
        if not updated:
            return {"ok": False, "message": "重命名失败，请确认快照存在且名称非空。"}
        if self.preview_snapshot_id == snapshot_id:
            self.preview_snapshot_name = updated.name
        return {
            "ok": True,
            "message": f"已重命名为「{updated.name}」",
            "state": self.build_state_payload(),
        }

    def delete_save_backup(self, snapshot_id: str) -> Dict[str, object]:
        if self.preview_snapshot_id == snapshot_id:
            self.custom_save_path = None
            self.preview_snapshot_id = None
            self.preview_snapshot_name = ""
            self.refresh(user_initiated=False)
        removed = self.save_backups.delete_snapshot(snapshot_id)
        if not removed:
            return {"ok": False, "message": "未找到要删除的本地快照。"}
        return {
            "ok": True,
            "message": "已删除本地快照副本（未影响游戏存档）",
            "state": self.build_state_payload(),
        }

    def reveal_snapshot(self, snapshot_id: str) -> Dict[str, object]:
        snap = self.save_backups.get_snapshot(snapshot_id)
        if not snap:
            return {"ok": False, "message": "未找到该快照文件。"}
        fp = Path(snap.file_path)
        if not fp.is_file():
            return {"ok": False, "message": "快照文件已不存在。"}
        try:
            _open_in_explorer(fp, select_file=True)
            return {"ok": True, "message": "已在资源管理器中定位该快照文件"}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def preview_snapshot(self, snapshot_id: str) -> Dict[str, object]:
        snap = self.save_backups.get_snapshot(snapshot_id)
        if not snap or not Path(snap.file_path).is_file():
            return {"ok": False, "message": "快照文件不存在，无法预览。"}
        self.custom_save_path = Path(snap.file_path)
        self.preview_snapshot_id = snap.snapshot_id
        self.preview_snapshot_name = snap.name
        self.slot_index = None
        try:
            state = self.refresh(user_initiated=True)
            return {
                "ok": True,
                "message": f"正在只读预览快照「{snap.name}」的成就与收集进度",
                "state": state,
            }
        except Exception as exc:
            self.custom_save_path = None
            self.preview_snapshot_id = None
            self.preview_snapshot_name = ""
            state = self.refresh(user_initiated=False)
            return {"ok": False, "message": f"快照解析失败：{exc}", "state": state}

    def exit_snapshot_preview(self) -> Dict[str, object]:
        return self.reset_save_path()

    def update_backup_prefs(
        self,
        auto_backup_on_startup: Optional[bool] = None,
        lock_while_game_running: Optional[bool] = None,
    ) -> Dict[str, object]:
        self.save_backups.update_prefs(
            auto_backup_on_startup=auto_backup_on_startup,
            lock_while_game_running=lock_while_game_running,
        )
        return {
            "ok": True,
            "message": "已保存安全与备份策略",
            "state": self.build_state_payload(),
        }

    # ── Drop Helper API ─────────────────────────────────────────────────────
    def scan_data0(self) -> Dict[str, object]:
        candidates = find_ds3_data0_candidates()
        if candidates:
            self.data0_path = str(candidates[0])
            return {"ok": True, "path": self.data0_path, "state": self.build_state_payload()}
        return {"ok": False, "path": "", "state": self.build_state_payload()}

    def browse_data0(self) -> Dict[str, object]:
        if not self._on_browse_data0:
            return {"ok": False, "path": ""}
        chosen = self._on_browse_data0()
        if chosen:
            resolved = resolve_input_path(chosen)
            self.data0_path = str(resolved) if resolved else chosen
            return {"ok": True, "path": self.data0_path, "state": self.build_state_payload()}
        return {"ok": False, "path": ""}

    def open_output_dir(self) -> Dict[str, object]:
        out = output_dir()
        out.mkdir(parents=True, exist_ok=True)
        try:
            _open_in_explorer(out, select_file=False)
            return {"ok": True, "path": str(out)}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def inspect_data0(self, raw_path: str) -> Dict[str, object]:
        path = resolve_input_path(raw_path or self.data0_path)
        if not path or not path.is_file():
            return {"ok": False, "message": "未找到有效的 Data0.bdt，请先选择或扫描游戏路径。", "report": ""}
        self.data0_path = str(path)
        try:
            rep = inspect_data0(path)
            return {"ok": True, "message": "已完成只读掉率检查", "report": rep.text}
        except (DropModError, OSError, ValueError) as exc:
            return {"ok": False, "message": f"检查失败：{exc}", "report": str(exc)}

    def generate_drop_mod(
        self,
        raw_path: str,
        mode: str = "covenant",
        covenant_keys: Optional[Sequence[str]] = None,
        extra_goods_raw: str = "",
        quantity: int = 1,
    ) -> Dict[str, object]:
        return self._run_drop_build(
            raw_path=raw_path,
            mode=mode,
            covenant_keys=covenant_keys,
            extra_goods_raw=extra_goods_raw,
            quantity=quantity,
            install=False,
        )

    def install_drop_mod(
        self,
        raw_path: str,
        mode: str = "covenant",
        covenant_keys: Optional[Sequence[str]] = None,
        extra_goods_raw: str = "",
        quantity: int = 1,
    ) -> Dict[str, object]:
        return self._run_drop_build(
            raw_path=raw_path,
            mode=mode,
            covenant_keys=covenant_keys,
            extra_goods_raw=extra_goods_raw,
            quantity=quantity,
            install=True,
        )

    def _run_drop_build(
        self,
        *,
        raw_path: str,
        mode: str,
        covenant_keys: Optional[Sequence[str]],
        extra_goods_raw: str,
        quantity: int,
        install: bool,
    ) -> Dict[str, object]:
        path = resolve_input_path(raw_path or self.data0_path)
        if not path or not path.is_file():
            return {"ok": False, "message": "请先选择有效的 Data0.bdt 文件。", "log": ""}
        self.data0_path = str(path)

        try:
            qty = max(1, min(99, int(quantity)))
        except (TypeError, ValueError):
            qty = 1

        try:
            extra_ids = parse_extra_goods(extra_goods_raw) if extra_goods_raw.strip() else []
            keys_list = list(covenant_keys) if covenant_keys is not None else None
            if mode == "covenant" and not keys_list and not extra_ids:
                return {"ok": False, "message": "请至少勾选一种誓约道具，或填写额外 Goods ID。", "log": ""}

            generated = generate_mod(
                path,
                output=output_dir(),
                mode=mode,
                covenant_keys=keys_list,
                extra_goods_ids=extra_ids,
                quantity=qty,
                verify_roundtrip=True,
            )
            lines = []
            if generated.used_backup:
                lines.append(f"[*] 已基于干净的原版备份重新生成：{generated.source_path}")
            lines.append(generated.report_text)
            lines.append(f"[成功] Mod 包已输出到：{generated.output_dir.resolve()}")
            lines.append(f"  - 参数文件：{generated.patched_bdt.resolve()}")
            lines.append(f"  - Mod Engine 配置：{generated.modengine_ini.resolve()}")

            msg = f"Mod 包已生成到 {generated.output_dir}"
            if install:
                installed = install_generated_mod(path, generated)
                lines.append("")
                lines.append(f"[安装] {installed.message}")
                msg = installed.message

            return {
                "ok": True,
                "message": msg,
                "log": "\n".join(lines),
                "state": self.build_state_payload(),
            }
        except (DropModError, OSError, ValueError) as exc:
            return {
                "ok": False,
                "message": f"操作失败：{exc}",
                "log": f"[错误] {exc}",
                "state": self.build_state_payload(),
            }

    def restore_drop_mod(self, raw_path: str = "") -> Dict[str, object]:
        target = resolve_input_path(raw_path or self.data0_path) if (raw_path or self.data0_path) else None
        res = restore_original_data0(
            target_path=target,
            detected_candidates=find_ds3_data0_candidates(),
        )
        lines = [f"[*] {line}" for line in res.logs]
        if res.ok:
            lines.append(f"[成功] {res.message}")
            if res.sha256:
                lines.append(f"SHA-256: {res.sha256}")
        else:
            lines.append(f"[错误] {res.message}")
        return {
            "ok": res.ok,
            "message": res.message,
            "log": "\n".join(lines),
            "state": self.build_state_payload(),
        }

    # ── Overlay & Window Control API ────────────────────────────────────────
    def refresh_overlay_status(self) -> Dict[str, object]:
        return self.build_state_payload()

    def write_borderless_xml(self) -> Dict[str, object]:
        ok, msg = configure_ds3_borderless_graphics_xml()
        return {"ok": ok, "message": msg, "state": self.build_state_payload()}

    def toggle_ds3_borderless(self) -> Dict[str, object]:
        ok, msg = toggle_ds3_borderless()
        return {"ok": ok, "message": msg, "state": self.build_state_payload()}

    def toggle_topmost(self) -> Dict[str, object]:
        self.topmost = not self.topmost
        self._notify_prefs_changed()
        return self.build_state_payload()

    def cycle_alpha(self) -> Dict[str, object]:
        self.alpha_index = (self.alpha_index + 1) % len(WEB_ALPHAS)
        self._notify_prefs_changed()
        return self.build_state_payload()

    def toggle_dock(self) -> Dict[str, object]:
        self.dock_side = "left" if self.dock_side == "right" else "right"
        self._notify_prefs_changed()
        return self.build_state_payload()

    def switch_to_mini(self) -> Dict[str, object]:
        if self._on_switch_mini:
            self._on_switch_mini()
        return {"ok": True}

    def window_minimize(self) -> None:
        if self._on_window_action:
            self._on_window_action("minimize")

    def window_toggle_maximize(self) -> None:
        if self._on_window_action:
            self._on_window_action("maximize")

    def window_close(self) -> None:
        if self._on_window_action:
            self._on_window_action("close")
