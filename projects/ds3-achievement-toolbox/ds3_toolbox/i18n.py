"""Locale detection, persistence, and string lookup for the toolbox."""

from __future__ import annotations

import json
import locale
import os
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from .paths import output_dir, resource_root

SUPPORTED_LOCALES = ("zh-CN", "ja", "en")
DEFAULT_LOCALE = "en"
SYSTEM_PREFERENCE = "system"

_HTML_LANG = {
    "zh-CN": "zh-CN",
    "ja": "ja",
    "en": "en",
}

_current_locale = DEFAULT_LOCALE
_preference = SYSTEM_PREFERENCE
_catalogs: Dict[str, Dict[str, str]] = {}
_initialized = False


def locales_dir() -> Path:
    return resource_root() / "ds3_toolbox" / "locales"


def prefs_path() -> Path:
    return output_dir() / "ui_prefs.json"


def html_lang(code: Optional[str] = None) -> str:
    return _HTML_LANG.get(code or current_locale(), "en")


def current_locale() -> str:
    ensure_initialized()
    return _current_locale


def current_preference() -> str:
    ensure_initialized()
    return _preference


def normalize_locale(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    text = str(raw).strip().replace("_", "-")
    if not text:
        return None
    lowered = text.lower()
    if lowered in {"system", "auto"}:
        return SYSTEM_PREFERENCE
    if lowered.startswith("zh"):
        return "zh-CN"
    if lowered.startswith("ja"):
        return "ja"
    if lowered.startswith("en"):
        return "en"
    return None


def detect_system_locale() -> str:
    candidates = []
    if os.name == "nt":
        try:
            import ctypes

            lang_id = int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
            primary = lang_id & 0x3FF
            if primary == 0x04:
                candidates.append("zh-CN")
            elif primary == 0x11:
                candidates.append("ja")
            elif primary == 0x09:
                candidates.append("en")
        except Exception:
            pass
    for getter in (locale.getlocale, locale.getdefaultlocale):
        try:
            value = getter()[0]
        except Exception:
            value = None
        if value:
            candidates.append(value)
    env_lang = os.environ.get("LANG") or os.environ.get("LC_ALL") or ""
    if env_lang:
        candidates.append(env_lang)
    for item in candidates:
        mapped = normalize_locale(item)
        if mapped in SUPPORTED_LOCALES:
            return mapped
    return DEFAULT_LOCALE


def _load_catalog(code: str) -> Dict[str, str]:
    if code in _catalogs:
        return _catalogs[code]
    path = locales_dir() / f"{code}.json"
    data: Dict[str, str] = {}
    if path.is_file():
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            data = {str(k): str(v) for k, v in raw.items()}
    _catalogs[code] = data
    return data


def load_strings(code: Optional[str] = None) -> Dict[str, str]:
    locale_code = code or current_locale()
    strings = dict(_load_catalog("en"))
    if locale_code != "en":
        strings.update(_load_catalog(locale_code))
    return strings


def t(key: str, **kwargs: Any) -> str:
    strings = load_strings()
    text = strings.get(key) or _load_catalog("en").get(key) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def _read_prefs() -> Dict[str, Any]:
    path = prefs_path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write_prefs(data: Mapping[str, Any]) -> None:
    path = prefs_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(data), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_locale(preference: Optional[str] = None) -> str:
    pref = normalize_locale(preference) if preference else None
    if pref in SUPPORTED_LOCALES:
        return pref
    return detect_system_locale()


def set_preference(preference: str, *, persist: bool = True) -> str:
    global _preference, _current_locale, _initialized
    mapped = normalize_locale(preference) or SYSTEM_PREFERENCE
    if mapped not in SUPPORTED_LOCALES and mapped != SYSTEM_PREFERENCE:
        mapped = SYSTEM_PREFERENCE
    _preference = mapped
    _current_locale = resolve_locale(None if mapped == SYSTEM_PREFERENCE else mapped)
    _initialized = True
    if persist:
        prefs = _read_prefs()
        prefs["locale"] = _preference
        _write_prefs(prefs)
    return _current_locale


def ensure_initialized() -> None:
    global _initialized, _preference, _current_locale
    if _initialized:
        return
    stored = str(_read_prefs().get("locale") or SYSTEM_PREFERENCE)
    mapped = normalize_locale(stored) or SYSTEM_PREFERENCE
    _preference = mapped if mapped in SUPPORTED_LOCALES or mapped == SYSTEM_PREFERENCE else SYSTEM_PREFERENCE
    _current_locale = resolve_locale(None if _preference == SYSTEM_PREFERENCE else _preference)
    _initialized = True


def reset_for_tests(*, preference: str = SYSTEM_PREFERENCE, locale_code: Optional[str] = None) -> None:
    """Force locale state in unit tests without touching user files."""
    global _initialized, _preference, _current_locale, _catalogs
    _catalogs = {}
    _preference = normalize_locale(preference) or SYSTEM_PREFERENCE
    if locale_code:
        _current_locale = normalize_locale(locale_code) or DEFAULT_LOCALE
        if _current_locale not in SUPPORTED_LOCALES:
            _current_locale = DEFAULT_LOCALE
    else:
        _current_locale = resolve_locale(None if _preference == SYSTEM_PREFERENCE else _preference)
    _initialized = True


def i18n_payload() -> Dict[str, Any]:
    ensure_initialized()
    return {
        "locale": _current_locale,
        "preference": _preference,
        "html_lang": html_lang(_current_locale),
        "supported": list(SUPPORTED_LOCALES),
        "strings": load_strings(_current_locale),
    }
