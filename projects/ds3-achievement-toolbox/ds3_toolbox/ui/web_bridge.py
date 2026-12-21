"""Backend controller and JS-bridge API for the WebView2 DS3 Achievement Toolbox."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import subprocess
import webbrowser
from typing import Callable, Dict, List, Optional, Sequence

from .. import __version__
from ..covenant_link import (
    is_covenant_related_achievement,
    link_for_item,
    recommended_covenant_keys,
)
from ..drop.game_icons import game_dir_from_data0, load_covenant_icon_sources
from ..drop.item_lot import COVENANT_ITEMS
from ..drop.locate import find_ds3_data0_candidates, launch_local_ds3, resolve_ds3_game_exe
from ..drop.service import (
    DropModError,
    apply_drop_mod as apply_game_drop_mod,
    classify_data0,
    detect_modified_drop_quantity,
    generate_mod,
    get_backup_status,
    inspect_data0,
    install_generated_mod,
    parse_extra_goods,
    resolve_input_path,
    restore_original_data0,
)
from ..guide.steam_icons import FALLBACK_ICON, load_achievement_icon_sources
from ..guide.save import find_save_files
from ..guide.tracker import AchievementStatus, GuideReport, build_report
from ..gear.tags import gear_display_labels
from ..gear.tracker import GearReport, build_gear_report
from ..keyitems.tracker import KeyItemReport, build_key_report
from ..paths import output_dir
from ..save_backup import SaveBackupManager
from ..guide.localize import (
    collectible_how,
    collectible_name,
    covenant_name,
    ng_short,
    report_ng_label,
    status_guide,
    status_hint,
)
from ..i18n import current_preference, ensure_initialized, i18n_payload, set_preference, t
from .theme import collectible_chips, display_desc, display_name, ng_badge_text
from .win32_overlay import (
    apply_ds3_borderless,
    configure_ds3_borderless_graphics_xml,
    describe_ds3_overlay_setup,
    restore_ds3_windowed,
)


WEB_ALPHAS = (1.0, 0.94, 0.86)


# Display names for farmable covenant offerings on the drop-rate tool page.
COVENANT_UI_META: Dict[str, Dict[str, str]] = {
    "concord": {"covenant_key": "darkmoon"},
    "shackle": {"covenant_key": "mound"},
    "sunlight": {"covenant_key": "sunlight"},
    "swordgrass": {"covenant_key": "watchdog"},
    "dregs": {"covenant_key": "aldrich"},
    "tongue": {"covenant_key": "rosaria"},
    "ornament": {"covenant_key": "spear"},
}


def icon_for_achievement(ach_id: str, collect_category: Optional[str] = None) -> str:
    """Fallback bundled icon used only when Steam achievement art is unavailable."""
    del ach_id, collect_category
    return FALLBACK_ICON


def _ng_short(ng_cycle: int) -> str:
    return ng_short(ng_cycle)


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
        on_toggle_passthrough: Optional[Callable[[], None]] = None,
        on_reset_mini_pos: Optional[Callable[[], None]] = None,
        on_window_action: Optional[Callable[[str], None]] = None,
        on_browse_data0: Optional[Callable[[], Optional[str]]] = None,
        on_browse_save: Optional[Callable[[], Optional[str]]] = None,
        on_browse_backup_dir: Optional[Callable[[], Optional[str]]] = None,
    ) -> None:
        ensure_initialized()
        self.initial_tab = initial_tab
        self.report: Optional[GuideReport] = None
        self.gear_report: Optional[GearReport] = None
        self.key_report: Optional[KeyItemReport] = None
        self.slot_index: Optional[int] = None
        self.explicit_pinned_id: Optional[str] = None
        self.data0_path: str = ""
        self.custom_save_path: Optional[Path] = None

        self.save_backups = SaveBackupManager(state_root=backup_root)

        # Window & overlay preferences
        self.topmost: bool = False
        self.alpha_index: int = 0
        self.dock_side: str = "right"
        self.mini_click_through: bool = True

        self._on_report_updated = on_report_updated
        self._on_prefs_changed = on_prefs_changed
        self._on_switch_mini = on_switch_mini
        self._on_toggle_passthrough = on_toggle_passthrough
        self._on_reset_mini_pos = on_reset_mini_pos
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

    def _game_exe_path(self) -> Optional[Path]:
        return resolve_ds3_game_exe(self.data0_path or None)

    def _rescan_game_install(self) -> None:
        if self.data0_path and Path(self.data0_path).is_file() and self._game_exe_path():
            return
        candidates = find_ds3_data0_candidates()
        if candidates:
            self.data0_path = str(candidates[0])
            return
        exe = resolve_ds3_game_exe()
        if exe is not None:
            data0 = exe.parent / "Data0.bdt"
            if data0.is_file():
                self.data0_path = str(data0)

    def _maybe_run_startup_backup(self) -> None:
        if not self.report or not self.report.save_path:
            return
        try:
            self.save_backups.ensure_startup_snapshot(
                self.report.save_path,
                character_name=self.report.character.name if self.report.character else "",
                character_level=self.report.character.level if self.report.character else 0,
                ng_label=report_ng_label(self.report) if self.report.character else "",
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
        return describe_ds3_overlay_setup()

    def _serialize_backup(self) -> Dict[str, object]:
        path = Path(self.data0_path) if self.data0_path else None
        file_path = path if path and path.is_file() else None
        state = classify_data0(file_path)
        quantity = None
        if state.kind in {"modified", "modified_no_backup"}:
            quantity = detect_modified_drop_quantity(file_path)
        if state.kind in {"modified", "modified_no_backup"}:
            text = t("drop.status_modified_qty", qty=quantity) if quantity else t("drop.status_modified")
            return {"text": text, "level": "warn", "kind": state.kind, "quantity": quantity or 0}
        if state.kind == "vanilla":
            return {"text": t("drop.status_vanilla"), "level": "ok", "kind": state.kind, "quantity": 0}
        if state.kind == "unknown":
            return {"text": t("drop.status_unknown"), "level": "warn", "kind": state.kind, "quantity": 0}
        return {"text": t("drop.file_missing"), "level": "warn", "kind": state.kind, "quantity": 0}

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
                "is_custom_path": self.custom_save_path is not None,
            }
        return {
            "detected": False,
            "file_name": "",
            "path": str(self.custom_save_path) if self.custom_save_path else "",
            "steam_folder_id": "",
            "size_mb": 0.0,
            "mtime_str": "",
            "is_custom_path": self.custom_save_path is not None,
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

    def _serialize_achievement(
        self,
        st: AchievementStatus,
        icon_sources: Optional[Dict[str, str]] = None,
    ) -> Dict[str, object]:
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
                    "name": collectible_name(item_st.item),
                    "name_en": item_st.item.name_en,
                    "how": collectible_how(item_st.item),
                    "ng_cycle": item_st.item.ng_cycle,
                    "ng_label": ng_badge_text(item_st.item.ng_cycle),
                    "covenant_key": link.covenant_key if link else "",
                    "covenant_name": covenant_name(link.covenant_name_zh) if link else "",
                }
            )
        owned_rows = [
            {
                "item_id": item_st.item.item_id,
                "name": collectible_name(item_st.item),
                "name_en": item_st.item.name_en,
            }
            for item_st in st.owned
        ]
        return {
            "ach_id": ach_id,
            "name": display_name(st),
            "name_en": st.definition.name_en,
            "desc": display_desc(st),
            "guide": status_guide(st),
            "hint": status_hint(st),
            "unlocked": bool(st.unlocked),
            "collect_category": st.definition.collect_category,
            "owned_count": st.owned_count,
            "total_count": st.total_count,
            "missing": missing_rows,
            "owned": owned_rows,
            "missing_covenant_keys": cov_keys,
            "is_covenant_related": is_covenant_related_achievement(ach_id),
            "icon": (icon_sources or {}).get(ach_id) or icon_for_achievement(ach_id),
        }

    def _serialize_gear(self) -> Dict[str, object]:
        report = self.gear_report
        if report is None:
            report = build_gear_report(
                save_path=self.custom_save_path if (self.custom_save_path and self.custom_save_path.is_file()) else None,
                slot_index=self.slot_index,
            )
            self.gear_report = report
        items = []
        for status in report.items:
            items.append(
                {
                    "item_id": status.item.item_id,
                    "category": status.item.category,
                    "category_label": t(f"gear.cat_{status.item.category}" if not status.item.category.startswith("armor_") else "gear.cat_armor"),
                    "name": status.item.name(),
                    "name_en": status.item.name_en,
                    "how": status.item.how(),
                    "owned": bool(status.owned),
                    "icon": status.icon,
                    "dlc": status.item.dlc,
                    "ng_cycle": status.item.ng_cycle,
                    "ng_label": ng_badge_text(status.item.ng_cycle) if status.item.ng_cycle else "",
                    "tags": list(status.item.tags),
                    "tag_labels": list(gear_display_labels(status.item.tags, status.item.ng_cycle)),
                }
            )
        return {
            "owned_count": report.owned_count,
            "total_count": report.total_count,
            "scan_ok": report.scan_ok,
            "category_owned": report.category_owned,
            "category_total": report.category_total,
            "items": items,
        }

    def _serialize_keys(self) -> Dict[str, object]:
        report = self.key_report
        if report is None:
            report = build_key_report(
                save_path=self.custom_save_path if (self.custom_save_path and self.custom_save_path.is_file()) else None,
                slot_index=self.slot_index,
            )
            self.key_report = report
        items = []
        for status in report.items:
            items.append(
                {
                    "item_id": status.item.item_id,
                    "category": status.item.category,
                    "category_label": t(f"keys.cat_{status.item.category}"),
                    "name": status.item.name(),
                    "name_en": status.item.name_en,
                    "how": status.item.how(),
                    "owned": bool(status.owned),
                    "icon": status.icon,
                    "dlc": status.item.dlc,
                    "collected": status.collected,
                    "total": status.total,
                    "quantity": status.quantity,
                }
            )
        return {
            "owned_count": report.owned_count,
            "total_count": report.total_count,
            "scan_ok": report.scan_ok,
            "category_owned": report.category_owned,
            "category_total": report.category_total,
            "items": items,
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
                    "ng_label": report_ng_label(report),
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

        unlocked_by_id = {
            item.definition.ach_id: bool(item.unlocked) for item in (report.achievements if report else [])
        }
        icon_sources = load_achievement_icon_sources(unlocked_by_id)
        achievements = [
            self._serialize_achievement(a, icon_sources) for a in (report.achievements if report else [])
        ]
        by_id = {a["ach_id"]: a for a in achievements}
        chip_rows = []
        for aid, short_label in collectible_chips():
            st = by_id.get(aid)
            if not st:
                continue
            owned_c = int(st["owned_count"])
            total_c = int(st["total_count"])
            done = bool(st["unlocked"]) or (total_c > 0 and len(st["missing"]) == 0)
            chip_rows.append(
                {
                    "ach_id": aid,
                    "label": short_label,
                    "owned": owned_c,
                    "total": total_c,
                    "done": done,
                }
            )

        recommended = recommended_covenant_keys(report)
        icon_sources = load_covenant_icon_sources(game_dir_from_data0(self.data0_path))
        covenants = []
        for cov in COVENANT_ITEMS:
            meta = COVENANT_UI_META.get(cov.key, {})
            covenants.append(
                {
                    "key": cov.key,
                    "item_id": cov.item_id,
                    "name_zh": cov.name_zh,
                    "name_en": cov.name_en,
                    "name": t(f"item.{cov.key}") if cov.key else cov.name_en,
                    "covenant_name": t(f"covenant.{meta.get('covenant_key', '')}") if meta.get("covenant_key") else cov.name_zh,
                    "icon": icon_sources.get(cov.key, "assets/icon_covenant.webp"),
                    "is_dlc_only": cov.key == "ornament",
                }
            )

        game_exe = self._game_exe_path()
        return {
            "version": __version__,
            "initial_tab": self.initial_tab,
            "game": {
                "detected": game_exe is not None,
                "exe_path": str(game_exe) if game_exe else "",
            },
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
            "gear": self._serialize_gear(),
            "keys": self._serialize_keys(),
            "collectible_chips": chip_rows,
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
            "i18n": i18n_payload(),
            "locale_preference": current_preference(),
        }

    # ── JS API Methods ──────────────────────────────────────────────────────
    def get_state(self) -> Dict[str, object]:
        return self.build_state_payload()

    def refresh(self, user_initiated: bool = True) -> Dict[str, object]:
        _ = user_initiated
        self._rescan_game_install()
        save_arg = self.custom_save_path if (self.custom_save_path and self.custom_save_path.is_file()) else None
        self.report = build_report(save_path=save_arg, slot_index=self.slot_index)
        if self.report and self.report.character:
            self.slot_index = self.report.character.index
        self.gear_report = build_gear_report(save_path=save_arg, slot_index=self.slot_index)
        self.key_report = build_key_report(save_path=save_arg, slot_index=self.slot_index)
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

    def _path_inside_backup_dir(self, path: Path) -> bool:
        try:
            Path(path).resolve().relative_to(self.save_backups.backup_dir.resolve())
            return True
        except (OSError, ValueError):
            return False

    def _live_save_path(self) -> Optional[Path]:
        if (
            self.custom_save_path
            and self.custom_save_path.is_file()
            and not self._path_inside_backup_dir(self.custom_save_path)
        ):
            return self.custom_save_path
        if (
            self.report
            and self.report.save_path
            and self.report.save_path.is_file()
            and not self._path_inside_backup_dir(self.report.save_path)
        ):
            return self.report.save_path
        found = find_save_files()
        return found[0] if found else None

    def _apply_target_path(self, snapshot_source: str) -> Optional[Path]:
        live = self._live_save_path()
        if live:
            return live
        if snapshot_source:
            source = Path(snapshot_source)
            if source.parent.is_dir() and not self._path_inside_backup_dir(source):
                return source
        return None

    # ── Save Detection & Backup API ─────────────────────────────────────────
    def browse_save_file(self) -> Dict[str, object]:
        if not self._on_browse_save:
            return {"ok": False, "message": t("api.no_file_dialog")}
        chosen = self._on_browse_save()
        if not chosen:
            return {"ok": False, "message": ""}
        p = Path(chosen)
        if not p.is_file():
            return {"ok": False, "message": t("api.save_missing_file")}
        self.custom_save_path = p
        self.slot_index = None
        try:
            state = self.refresh(user_initiated=True)
            return {"ok": True, "message": t("api.save_loaded", name=p.name), "state": state}
        except Exception as exc:
            self.custom_save_path = None
            state = self.refresh(user_initiated=False)
            return {"ok": False, "message": t("api.save_parse_fail", error=exc), "state": state}

    def reset_save_path(self) -> Dict[str, object]:
        self.custom_save_path = None
        self.slot_index = None
        state = self.refresh(user_initiated=True)
        return {"ok": True, "message": t("api.save_rescanned"), "state": state}

    def open_save_dir(self) -> Dict[str, object]:
        save_path = self.report.save_path if self.report else None
        if not save_path or not save_path.exists():
            return {"ok": False, "message": t("api.save_dir_missing")}
        try:
            _open_in_explorer(save_path, select_file=save_path.is_file())
            return {"ok": True, "message": t("api.save_dir_opened")}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def browse_backup_dir(self) -> Dict[str, object]:
        if not self._on_browse_backup_dir:
            return {"ok": False, "message": t("api.no_dir_dialog")}
        chosen = self._on_browse_backup_dir()
        if not chosen:
            return {"ok": False, "message": ""}
        try:
            new_dir = self.save_backups.set_backup_dir(Path(chosen))
            return {
                "ok": True,
                "message": t("api.backup_dir_set", path=new_dir),
                "state": self.build_state_payload(),
            }
        except OSError as exc:
            return {"ok": False, "message": t("api.backup_dir_fail", error=exc)}

    def open_backup_dir(self) -> Dict[str, object]:
        try:
            _open_in_explorer(self.save_backups.backup_dir, select_file=False)
            return {"ok": True, "message": t("api.backup_dir_opened")}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def create_save_backup(self, name: str = "") -> Dict[str, object]:
        source = self._live_save_path()
        if not source or not source.is_file():
            return {"ok": False, "message": t("api.backup_no_save")}
        report = self.report
        if not report or report.save_path != source:
            try:
                report = build_report(save_path=source, slot_index=self.slot_index)
            except Exception:
                report = self.report
        try:
            snap = self.save_backups.create_snapshot(
                source,
                name=name,
                is_auto=False,
                character_name=report.character.name if (report and report.character) else "",
                character_level=report.character.level if (report and report.character) else 0,
                ng_label=report_ng_label(report) if (report and report.character) else "",
                unlocked_count=report.unlocked_count if report else 0,
                total_count=report.total_count if report else 43,
            )
            return {
                "ok": True,
                "message": t("api.backup_created", name=snap.name),
                "snapshot_id": snap.snapshot_id,
                "state": self.build_state_payload(),
            }
        except OSError as exc:
            return {"ok": False, "message": t("api.backup_fail", error=exc)}

    def rename_save_backup(self, snapshot_id: str, new_name: str) -> Dict[str, object]:
        updated = self.save_backups.rename_snapshot(snapshot_id, new_name)
        if not updated:
            return {"ok": False, "message": t("api.rename_fail")}
        return {
            "ok": True,
            "message": t("api.renamed", name=updated.name),
            "state": self.build_state_payload(),
        }

    def delete_save_backup(self, snapshot_id: str) -> Dict[str, object]:
        removed = self.save_backups.delete_snapshot(snapshot_id)
        if not removed:
            return {"ok": False, "message": t("api.snap_missing")}
        return {
            "ok": True,
            "message": t("api.snap_deleted"),
            "state": self.build_state_payload(),
        }

    def apply_save_backup(self, snapshot_id: str) -> Dict[str, object]:
        snap = self.save_backups.get_snapshot(snapshot_id)
        if not snap:
            return {"ok": False, "message": t("api.snap_not_found")}

        overlay = describe_ds3_overlay_setup()
        if overlay.get("game_running"):
            return {"ok": False, "message": t("api.apply_game_running")}

        target = self._apply_target_path(snap.source_path)
        if not target:
            return {"ok": False, "message": t("api.apply_no_target")}

        pre_backup_name = ""
        if target.is_file():
            try:
                live_report = self.report
                if not live_report or live_report.save_path != target:
                    try:
                        live_report = build_report(save_path=target, slot_index=self.slot_index)
                    except Exception:
                        live_report = self.report
                pre = self.save_backups.create_snapshot(
                    target,
                    name=t("save.pre_apply_name", stamp=datetime.now().strftime("%m-%d %H:%M")),
                    is_auto=True,
                    character_name=live_report.character.name if (live_report and live_report.character) else "",
                    character_level=live_report.character.level if (live_report and live_report.character) else 0,
                    ng_label=report_ng_label(live_report) if (live_report and live_report.character) else "",
                    unlocked_count=live_report.unlocked_count if live_report else 0,
                    total_count=live_report.total_count if live_report else 43,
                )
                pre_backup_name = pre.name
            except Exception as exc:
                return {"ok": False, "message": t("api.backup_fail", error=exc)}

        try:
            self.save_backups.apply_snapshot(snapshot_id, target)
        except PermissionError:
            return {"ok": False, "message": t("api.apply_busy")}
        except (OSError, ValueError, FileNotFoundError) as exc:
            return {"ok": False, "message": t("api.apply_fail", error=exc)}

        keep_custom = (
            self.custom_save_path is not None
            and not self._path_inside_backup_dir(self.custom_save_path)
        )
        self.custom_save_path = target if keep_custom else None
        self.slot_index = None
        try:
            state = self.refresh(user_initiated=True)
        except Exception:
            state = self.build_state_payload()

        message = (
            t("api.apply_ok_backed", name=snap.name, backup=pre_backup_name)
            if pre_backup_name
            else t("api.apply_ok", name=snap.name)
        )
        return {"ok": True, "message": message, "state": state}

    def reveal_snapshot(self, snapshot_id: str) -> Dict[str, object]:
        snap = self.save_backups.get_snapshot(snapshot_id)
        if not snap:
            return {"ok": False, "message": t("api.snap_not_found")}
        fp = Path(snap.file_path)
        if not fp.is_file():
            return {"ok": False, "message": t("api.snap_gone")}
        try:
            _open_in_explorer(fp, select_file=True)
            return {"ok": True, "message": t("api.snap_revealed")}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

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
            "message": t("api.prefs_saved"),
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
            return {"ok": False, "message": t("api.data0_missing"), "report": ""}
        self.data0_path = str(path)
        try:
            rep = inspect_data0(path)
            return {"ok": True, "message": t("api.inspect_ok"), "report": rep.text}
        except (DropModError, OSError, ValueError) as exc:
            return {"ok": False, "message": t("api.inspect_fail", error=exc), "report": str(exc)}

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
        return self.apply_drop_mod(raw_path, mode, covenant_keys, extra_goods_raw, quantity)

    def apply_drop_mod(
        self,
        raw_path: str,
        mode: str = "covenant",
        covenant_keys: Optional[Sequence[str]] = None,
        extra_goods_raw: str = "",
        quantity: int = 1,
    ) -> Dict[str, object]:
        path = resolve_input_path(raw_path or self.data0_path)
        if not path or not path.is_file():
            return {"ok": False, "message": t("api.data0_required"), "log": ""}
        self.data0_path = str(path)
        try:
            qty = max(1, min(99, int(quantity)))
        except (TypeError, ValueError):
            qty = 1
        try:
            extra_ids = parse_extra_goods(extra_goods_raw) if extra_goods_raw.strip() else []
            keys_list = list(covenant_keys) if covenant_keys is not None else None
            if mode == "covenant" and not keys_list and not extra_ids:
                return {"ok": False, "message": t("api.need_covenant"), "log": ""}
            installed = apply_game_drop_mod(
                path,
                mode=mode,
                covenant_keys=keys_list,
                extra_goods_ids=extra_ids,
                quantity=qty,
            )
            return {
                "ok": True,
                "message": t("drop.apply_ok"),
                "log": installed.message,
                "state": self.build_state_payload(),
            }
        except (DropModError, OSError, ValueError) as exc:
            return {
                "ok": False,
                "message": t("api.op_fail", error=exc),
                "log": t("api.error_line", error=exc),
                "state": self.build_state_payload(),
            }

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
            return {"ok": False, "message": t("api.data0_required"), "log": ""}
        self.data0_path = str(path)

        try:
            qty = max(1, min(99, int(quantity)))
        except (TypeError, ValueError):
            qty = 1

        try:
            extra_ids = parse_extra_goods(extra_goods_raw) if extra_goods_raw.strip() else []
            keys_list = list(covenant_keys) if covenant_keys is not None else None
            if mode == "covenant" and not keys_list and not extra_ids:
                return {"ok": False, "message": t("api.need_covenant"), "log": ""}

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
                lines.append(t("api.generated_from_backup", path=generated.source_path))
            lines.append(generated.report_text)
            lines.append(t("api.mod_ok", path=generated.output_dir.resolve()))
            lines.append(t("api.mod_param", path=generated.patched_bdt.resolve()))
            lines.append(t("api.mod_ini", path=generated.modengine_ini.resolve()))

            msg = t("api.mod_generated", path=generated.output_dir)
            if install:
                installed = install_generated_mod(path, generated)
                lines.append("")
                lines.append(t("api.install_line", message=installed.message))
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
                "message": t("api.op_fail", error=exc),
                "log": t("api.error_line", error=exc),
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
            lines.append(t("api.success_line", message=res.message))
            if res.sha256:
                lines.append(f"SHA-256: {res.sha256}")
        else:
            lines.append(t("api.error_line", error=res.message))
        return {
            "ok": res.ok,
            "message": res.message,
            "log": "\n".join(lines),
            "state": self.build_state_payload(),
        }

    # ── Overlay & Window Control API ────────────────────────────────────────
    def refresh_overlay_status(self) -> Dict[str, object]:
        return self.build_state_payload()

    def refresh_runtime_status(self, raw_path: str = "") -> Dict[str, object]:
        """Cheap live check for game process and current Data0.bdt drop state."""
        if raw_path:
            resolved = resolve_input_path(raw_path)
            if resolved and resolved.is_file():
                self.data0_path = str(resolved)
        return {
            "ok": True,
            "overlay": self._serialize_overlay(),
            "drop": {
                "data0_path": self.data0_path,
                "backup": self._serialize_backup(),
            },
        }

    def write_borderless_xml(self) -> Dict[str, object]:
        ok, msg = configure_ds3_borderless_graphics_xml()
        return {"ok": ok, "message": msg, "state": self.build_state_payload()}

    def toggle_ds3_borderless(self) -> Dict[str, object]:
        ok, msg = apply_ds3_borderless()
        return {"ok": ok, "message": msg, "state": self.build_state_payload()}

    def fill_ds3_screen(self) -> Dict[str, object]:
        ok, msg = apply_ds3_borderless()
        return {"ok": ok, "message": msg, "state": self.build_state_payload()}

    def restore_ds3_window(self) -> Dict[str, object]:
        ok, msg = restore_ds3_windowed()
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

    def toggle_passthrough(self) -> Dict[str, object]:
        if self._on_toggle_passthrough:
            self._on_toggle_passthrough()
        else:
            self.mini_click_through = not self.mini_click_through
        return self.build_state_payload()

    def reset_mini_pos(self) -> Dict[str, object]:
        self.dock_side = "right"
        if self._on_reset_mini_pos:
            self._on_reset_mini_pos()
        else:
            self._notify_prefs_changed()
        return {"ok": True, "message": t("api.mini_reset"), "state": self.build_state_payload()}

    def window_minimize(self) -> None:
        if self._on_window_action:
            self._on_window_action("minimize")

    def window_toggle_maximize(self) -> None:
        if self._on_window_action:
            self._on_window_action("maximize")

    def window_close(self) -> None:
        if self._on_window_action:
            self._on_window_action("close")

    def set_locale(self, preference: str) -> Dict[str, object]:
        set_preference(preference or "system")
        self._notify_prefs_changed()
        self._notify_report_updated()
        payload = self.build_state_payload()
        payload["ok"] = True
        payload["message"] = t("api.locale_saved")
        return payload

    def open_website(self) -> Dict[str, object]:
        url = "https://maingamers.com"
        try:
            webbrowser.open(url)
        except Exception as exc:
            return {"ok": False, "message": t("api.website_fail", error=str(exc))}
        return {"ok": True, "message": t("api.website_opened")}

    def launch_game(self) -> Dict[str, object]:
        self._rescan_game_install()
        ok, _exe, reason = launch_local_ds3(self.data0_path or None)
        if not ok:
            message = t("api.game_not_found") if reason == "missing" else t("api.game_launch_fail", error=reason)
            return {"ok": False, "message": message, "state": self.build_state_payload()}
        return {"ok": True, "message": t("api.game_launched"), "state": self.build_state_payload()}
