"""Local backup snapshot manager for Dark Souls III saves.

Creates independent local copies of the player's save file, and can restore a
chosen snapshot back onto the live save after the caller confirms.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import uuid
from typing import Dict, List, Optional

from .i18n import t
from .paths import legacy_save_backup_dirs, save_backup_dir


@dataclass
class SaveSnapshot:
    snapshot_id: str
    name: str
    file_path: str
    source_path: str
    created_at: str
    size_bytes: int
    sha256: str
    character_name: str = ""
    character_level: int = 0
    ng_label: str = ""
    unlocked_count: int = 0
    total_count: int = 43
    is_auto: bool = False

    def to_dict(self) -> Dict[str, object]:
        data = asdict(self)
        data["size_mb"] = round(self.size_bytes / (1024 * 1024), 1)
        data["exists"] = Path(self.file_path).is_file()
        return data


@dataclass
class BackupConfig:
    backup_dir: str
    auto_backup_on_startup: bool = False
    lock_while_game_running: bool = True


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return str(left) == str(right)


def _dir_has_backup_state(path: Path) -> bool:
    if not path.is_dir():
        return False
    if (path / "config.json").is_file() or (path / "snapshots.json").is_file():
        return True
    try:
        return any(path.iterdir())
    except OSError:
        return False


def _dir_has_snapshots(path: Path) -> bool:
    if not path.is_dir():
        return False
    if (path / "snapshots.json").is_file():
        return True
    try:
        for child in path.iterdir():
            if child.is_dir() and (child / "DS30000.sl2").is_file():
                return True
            if child.is_file() and child.suffix.lower() == ".sl2":
                return True
    except OSError:
        return False
    return False


def _is_within(path: Path, root: Path) -> bool:
    try:
        resolved = path.resolve()
        root_resolved = root.resolve()
        return resolved == root_resolved or root_resolved in resolved.parents
    except OSError:
        return False


def _rewrite_under(path_text: str, old_root: Path, new_root: Path) -> str:
    if not path_text:
        return path_text
    try:
        relative = Path(path_text).resolve().relative_to(old_root.resolve())
    except (OSError, ValueError):
        return path_text
    return str((new_root / relative).resolve())


def _copy_backup_tree(source: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for child in source.iterdir():
        if child.name == "config.json":
            continue
        target = dest / child.name
        if target.exists():
            continue
        if child.is_dir():
            shutil.copytree(child, target)
        elif child.is_file():
            shutil.copy2(child, target)


def _load_manifest_entries(manifest: Path) -> List[object]:
    if not manifest.is_file():
        return []
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    return raw if isinstance(raw, list) else []


def _rewrite_snapshot_manifest(manifest: Path, old_root: Path, new_root: Path) -> None:
    raw = _load_manifest_entries(manifest)
    if not raw:
        return
    changed = False
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        original = str(entry.get("file_path") or "")
        rewritten = _rewrite_under(original, old_root, new_root)
        if rewritten != original:
            entry["file_path"] = rewritten
            changed = True
    if changed:
        manifest.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")


def _merge_snapshot_manifests(source: Path, dest: Path, old_root: Path, new_root: Path) -> None:
    dest_manifest = dest / "snapshots.json"
    source_manifest = source / "snapshots.json"
    dest_entries = _load_manifest_entries(dest_manifest)
    source_entries = _load_manifest_entries(source_manifest)
    if not dest_entries and not source_entries:
        return

    merged: List[object] = []
    seen: set[str] = set()
    for entry in dest_entries + source_entries:
        if not isinstance(entry, dict):
            continue
        snapshot_id = str(entry.get("snapshot_id") or "")
        if snapshot_id and snapshot_id in seen:
            continue
        rewritten = dict(entry)
        rewritten["file_path"] = _rewrite_under(str(entry.get("file_path") or ""), old_root, new_root)
        merged.append(rewritten)
        if snapshot_id:
            seen.add(snapshot_id)

    dest.mkdir(parents=True, exist_ok=True)
    dest_manifest.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


def _copy_without_overwrite(source: Path, dest: Path) -> None:
    if source.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for child in source.iterdir():
            _copy_without_overwrite(child, dest / child.name)
        return
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)


def _assert_copied(source: Path, dest: Path) -> None:
    if source.is_file():
        if not dest.is_file():
            raise OSError(t("save.migrate_copy_fail", path=source))
        return
    if not source.is_dir():
        return
    if not dest.is_dir():
        raise OSError(t("save.migrate_copy_fail", path=source))
    for child in source.iterdir():
        _assert_copied(child, dest / child.name)


def _remove_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.is_file():
        path.unlink()


def _collect_backup_items(source: Path, dest: Path) -> List[Path]:
    items: List[Path] = []

    def walk(current: Path) -> None:
        try:
            children = list(current.iterdir())
        except OSError as exc:
            raise OSError(t("save.migrate_read_fail", path=current)) from exc
        for child in children:
            if _same_path(current, source) and child.name == "config.json":
                continue
            if _same_path(child, dest):
                continue
            if child.is_dir() and _is_within(dest, child):
                walk(child)
                continue
            items.append(child)

    walk(source)
    return items


def migrate_save_backups(source: Path, dest: Path) -> Path:
    """Move snapshot folders and snapshots.json from source to dest.

    config.json stays in the original state folder. Existing files in dest are kept.
    """
    source = Path(source)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if not source.is_dir() or _same_path(source, dest):
        return dest

    items = _collect_backup_items(source, dest)
    for item in items:
        relative = item.resolve().relative_to(source.resolve())
        target = dest / relative
        _copy_without_overwrite(item, target)
        _assert_copied(item, target)

    _merge_snapshot_manifests(source, dest, source, dest)

    for item in items:
        if item.exists():
            _remove_path(item)

    if _is_within(source, dest) and not _same_path(source, dest):
        try:
            if source.is_dir() and not any(source.iterdir()):
                source.rmdir()
        except OSError:
            pass
    return dest


def migrate_legacy_save_backups(
    dest: Path,
    legacy_dirs: Optional[List[Path]] = None,
) -> Path:
    """Copy old exe-side save backups into the Documents default folder once."""
    dest = Path(dest)
    if (dest / "config.json").is_file() or (dest / "snapshots.json").is_file():
        return dest

    sources = list(legacy_dirs) if legacy_dirs is not None else legacy_save_backup_dirs()
    for legacy in sources:
        if _same_path(legacy, dest) or not _dir_has_backup_state(legacy):
            continue

        dest.mkdir(parents=True, exist_ok=True)
        config_data: Dict[str, object] = {}
        config_src = legacy / "config.json"
        backup_root = legacy
        if config_src.is_file():
            try:
                raw = json.loads(config_src.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    config_data = dict(raw)
                    custom = str(raw.get("backup_dir") or "").strip()
                    if custom:
                        backup_root = Path(custom)
            except (OSError, ValueError, TypeError):
                config_data = {}

        snapshots_lived_in_legacy = _same_path(backup_root, legacy) or not backup_root.exists()
        if snapshots_lived_in_legacy:
            _copy_backup_tree(legacy, dest)
            _rewrite_snapshot_manifest(dest / "snapshots.json", legacy, dest)
            config_data["backup_dir"] = str(dest.resolve())
        elif "backup_dir" not in config_data:
            config_data["backup_dir"] = str(backup_root)

        config_data.setdefault("auto_backup_on_startup", False)
        config_data.setdefault("lock_while_game_running", True)
        (dest / "config.json").write_text(
            json.dumps(config_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return dest
    return dest


class SaveBackupManager:
    """Manages local copies of DS30000.sl2 and snapshot metadata."""

    def __init__(self, state_root: Optional[Path] = None) -> None:
        if state_root is None:
            self._state_root = save_backup_dir()
            migrate_legacy_save_backups(self._state_root)
        else:
            self._state_root = Path(state_root)
        self._config_path = self._state_root / "config.json"
        self._config = self._load_config()
        self._recover_stranded_backups()

    @property
    def backup_dir(self) -> Path:
        return Path(self._config.backup_dir)

    @property
    def config(self) -> BackupConfig:
        return self._config

    def _manifest_path(self) -> Path:
        return self.backup_dir / "snapshots.json"

    def _load_config(self) -> BackupConfig:
        default_dir = str(self._state_root)
        if self._config_path.is_file():
            try:
                raw = json.loads(self._config_path.read_text(encoding="utf-8"))
                return BackupConfig(
                    backup_dir=str(raw.get("backup_dir") or default_dir),
                    auto_backup_on_startup=bool(raw.get("auto_backup_on_startup", False)),
                    lock_while_game_running=bool(raw.get("lock_while_game_running", True)),
                )
            except (OSError, ValueError, TypeError):
                pass
        return BackupConfig(backup_dir=default_dir)

    def _save_config(self) -> None:
        self._state_root.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(
            json.dumps(asdict(self._config), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _recover_stranded_backups(self) -> None:
        """Move leftover snapshots from the state folder into the active backup folder."""
        current = self.backup_dir
        if _same_path(self._state_root, current) or not _dir_has_snapshots(self._state_root):
            return
        try:
            current.mkdir(parents=True, exist_ok=True)
            migrate_save_backups(self._state_root, current)
        except OSError:
            return

    def set_backup_dir(self, new_dir: Path) -> Path:
        resolved = Path(new_dir).expanduser().resolve()
        resolved.mkdir(parents=True, exist_ok=True)
        old_dir = self.backup_dir
        if not _same_path(old_dir, resolved):
            migrate_save_backups(old_dir, resolved)
            if (
                not _same_path(self._state_root, old_dir)
                and not _same_path(self._state_root, resolved)
                and _dir_has_snapshots(self._state_root)
            ):
                migrate_save_backups(self._state_root, resolved)
        self._config.backup_dir = str(resolved)
        self._save_config()
        return resolved

    def update_prefs(
        self,
        *,
        auto_backup_on_startup: Optional[bool] = None,
        lock_while_game_running: Optional[bool] = None,
    ) -> BackupConfig:
        if auto_backup_on_startup is not None:
            self._config.auto_backup_on_startup = bool(auto_backup_on_startup)
        if lock_while_game_running is not None:
            self._config.lock_while_game_running = bool(lock_while_game_running)
        self._save_config()
        return self._config

    def _snapshot_folder(self, snapshot_id: str) -> Path:
        return self.backup_dir / snapshot_id

    def _path_inside_backup_dir(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.backup_dir.resolve())
            return True
        except (OSError, ValueError):
            return False

    def _shorten_snapshot_folder(self, item: SaveSnapshot) -> bool:
        """Rename legacy long folders to the snapshot id. Metadata stays in snapshots.json."""
        src = Path(item.file_path)
        if not src.is_file() or not self._path_inside_backup_dir(src):
            return False
        dest_folder = self._snapshot_folder(item.snapshot_id)
        dest_file = dest_folder / src.name
        try:
            if src.resolve() == dest_file.resolve():
                return False
        except OSError:
            return False
        if dest_file.exists():
            return False
        try:
            dest_folder.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest_file))
            parent = src.parent
            try:
                same_root = parent.resolve() == self.backup_dir.resolve()
            except OSError:
                same_root = False
            if (
                not same_root
                and parent.is_dir()
                and self._path_inside_backup_dir(parent)
                and not any(parent.iterdir())
            ):
                parent.rmdir()
            item.file_path = str(dest_file)
            return True
        except OSError:
            return False

    def _load_snapshots(self) -> List[SaveSnapshot]:
        manifest = self._manifest_path()
        if not manifest.is_file():
            return []
        try:
            raw = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return []
            items: List[SaveSnapshot] = []
            for entry in raw:
                if not isinstance(entry, dict):
                    continue
                fp = str(entry.get("file_path") or "")
                if not fp or not Path(fp).is_file():
                    continue
                items.append(
                    SaveSnapshot(
                        snapshot_id=str(entry.get("snapshot_id") or uuid.uuid4().hex[:10]),
                        name=str(entry.get("name") or t("save.unnamed")),
                        file_path=fp,
                        source_path=str(entry.get("source_path") or ""),
                        created_at=str(entry.get("created_at") or ""),
                        size_bytes=int(entry.get("size_bytes") or Path(fp).stat().st_size),
                        sha256=str(entry.get("sha256") or ""),
                        character_name=str(entry.get("character_name") or ""),
                        character_level=int(entry.get("character_level") or 0),
                        ng_label=str(entry.get("ng_label") or ""),
                        unlocked_count=int(entry.get("unlocked_count") or 0),
                        total_count=int(entry.get("total_count") or 43),
                        is_auto=bool(entry.get("is_auto", False)),
                    )
                )
        except (OSError, ValueError, TypeError):
            return []

        changed = False
        for item in items:
            if self._shorten_snapshot_folder(item):
                changed = True
        if changed:
            try:
                self._save_snapshots(items)
            except OSError:
                pass
        return items

    def _save_snapshots(self, items: List[SaveSnapshot]) -> None:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._manifest_path().write_text(
            json.dumps([asdict(item) for item in items], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def list_snapshots(self) -> List[SaveSnapshot]:
        return self._load_snapshots()

    def get_snapshot(self, snapshot_id: str) -> Optional[SaveSnapshot]:
        for item in self._load_snapshots():
            if item.snapshot_id == snapshot_id:
                return item
        return None

    def create_snapshot(
        self,
        source_save: Path,
        name: str = "",
        *,
        is_auto: bool = False,
        character_name: str = "",
        character_level: int = 0,
        ng_label: str = "",
        unlocked_count: int = 0,
        total_count: int = 43,
    ) -> SaveSnapshot:
        src = Path(source_save)
        if not src.is_file():
            raise FileNotFoundError(t("save.no_file", path=src))

        self.backup_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        stamp_display = now.strftime("%Y-%m-%d %H:%M")

        clean_name = name.strip()
        if not clean_name:
            if is_auto:
                clean_name = t("save.auto_name", stamp=stamp_display)
            else:
                prefix = f"{ng_label} · " if ng_label else ""
                clean_name = t("save.manual_name", prefix=prefix, stamp=now.strftime("%m-%d %H:%M"))

        snap_id = f"bk_{uuid.uuid4().hex[:10]}"
        dest_folder = self._snapshot_folder(snap_id)
        dest_folder.mkdir(parents=True, exist_ok=True)
        dest_file = dest_folder / src.name

        shutil.copy2(src, dest_file)
        sha = _sha256_file(dest_file)
        size_bytes = dest_file.stat().st_size

        snap = SaveSnapshot(
            snapshot_id=snap_id,
            name=clean_name,
            file_path=str(dest_file),
            source_path=str(src),
            created_at=stamp_display,
            size_bytes=size_bytes,
            sha256=sha,
            character_name=character_name,
            character_level=character_level,
            ng_label=ng_label,
            unlocked_count=unlocked_count,
            total_count=total_count,
            is_auto=is_auto,
        )

        items = self._load_snapshots()
        items.insert(0, snap)
        self._save_snapshots(items)
        return snap

    def ensure_startup_snapshot(
        self,
        source_save: Optional[Path],
        *,
        character_name: str = "",
        character_level: int = 0,
        ng_label: str = "",
        unlocked_count: int = 0,
        total_count: int = 43,
    ) -> Optional[SaveSnapshot]:
        if not self._config.auto_backup_on_startup or not source_save or not Path(source_save).is_file():
            return None
        current_sha = _sha256_file(Path(source_save))
        existing = self._load_snapshots()
        if existing and existing[0].sha256 == current_sha:
            return None
        return self.create_snapshot(
            Path(source_save),
            name=t("save.startup_name"),
            is_auto=True,
            character_name=character_name,
            character_level=character_level,
            ng_label=ng_label,
            unlocked_count=unlocked_count,
            total_count=total_count,
        )

    def rename_snapshot(self, snapshot_id: str, new_name: str) -> Optional[SaveSnapshot]:
        clean = new_name.strip()
        if not clean:
            return None
        items = self._load_snapshots()
        target: Optional[SaveSnapshot] = None
        for item in items:
            if item.snapshot_id == snapshot_id:
                item.name = clean
                target = item
                break
        if target is not None:
            self._save_snapshots(items)
        return target

    def delete_snapshot(self, snapshot_id: str) -> bool:
        items = self._load_snapshots()
        kept: List[SaveSnapshot] = []
        removed: Optional[SaveSnapshot] = None
        for item in items:
            if item.snapshot_id == snapshot_id and removed is None:
                removed = item
            else:
                kept.append(item)
        if removed is None:
            return False

        # Delete only files inside our backup directory, never touching live game saves
        try:
            fp = Path(removed.file_path).resolve()
            bk_root = self.backup_dir.resolve()
            if bk_root in fp.parents:
                if fp.is_file():
                    fp.unlink()
                parent = fp.parent
                if parent != bk_root and parent.is_dir() and not any(parent.iterdir()):
                    parent.rmdir()
        except OSError:
            pass

        self._save_snapshots(kept)
        return True

    def apply_snapshot(self, snapshot_id: str, target_save: Path) -> SaveSnapshot:
        snap = self.get_snapshot(snapshot_id)
        if snap is None:
            raise FileNotFoundError(t("api.snap_not_found"))

        src = Path(snap.file_path)
        if not src.is_file():
            raise FileNotFoundError(t("api.snap_gone"))

        dest = Path(target_save)
        if src.resolve() == dest.resolve():
            raise ValueError(t("api.apply_same_file"))

        expected = snap.sha256 or _sha256_file(src)
        if snap.sha256 and _sha256_file(src) != snap.sha256:
            raise ValueError(t("api.apply_hash"))

        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".applying")
        try:
            shutil.copy2(src, tmp)
            if _sha256_file(tmp) != expected:
                raise ValueError(t("api.apply_hash"))
            tmp.replace(dest)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return snap
