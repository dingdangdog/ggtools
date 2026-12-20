"""Ember Obsidian & Antique Gold design tokens for DS3 Achievement Toolbox."""

from __future__ import annotations

from typing import Tuple

from ..guide.localize import ng_badge, status_desc, status_name
from ..guide.tracker import AchievementStatus
from ..i18n import t

# ── Color Palette: Ember Obsidian & Antique Gold ────────────────────────────
BG_DEEP = "#0c0b0a"
BG_PANEL = "#13110f"
BG_CARD = "#1a1714"
BG_CARD_HOVER = "#231e19"
BG_CARD_ACTIVE = "#2b2319"
BG_INPUT = "#171411"
BG_CALLOUT = "#1c1813"

BORDER = "#2d251d"
BORDER_SUBTLE = "#211c16"
BORDER_GOLD = "#6b532e"
BORDER_GOLD_BRIGHT = "#9b7a44"

GOLD = "#d8b46c"
GOLD_BRIGHT = "#f3d89c"
GOLD_DIM = "#8f7545"
EMBER = "#e07a3a"
EMBER_BG = "#2c1c13"

TEXT = "#efe6d5"
TEXT_SUB = "#b8a991"
TEXT_MUTED = "#7e715e"

OK = "#6bc082"
OK_BG = "#16261b"
OK_BORDER = "#294a32"

MISS = "#e07466"
MISS_BG = "#2b1715"
MISS_BORDER = "#5a2b26"

WARN_BG = "#2b1914"
WARN_FG = "#ffd4c8"
WARN_BORDER = "#693529"

BADGE_NG_BG = "#261f15"
BADGE_PIN_BG = "#2e2415"

# ── Typography ──────────────────────────────────────────────────────────────
FONT_FAMILY = "Microsoft YaHei UI"
FONT_MONO_FAMILY = "Consolas"

FONT_DISPLAY = (FONT_FAMILY, 18, "bold")
FONT_HERO = (FONT_FAMILY, 13, "bold")
FONT_TITLE = (FONT_FAMILY, 11, "bold")
FONT_SECTION = (FONT_FAMILY, 9, "bold")
FONT_BODY = (FONT_FAMILY, 9)
FONT_BODY_BOLD = (FONT_FAMILY, 9, "bold")
FONT_SMALL = (FONT_FAMILY, 8)
FONT_SMALL_BOLD = (FONT_FAMILY, 8, "bold")
FONT_MONO = (FONT_MONO_FAMILY, 9)

COLLECTIBLE_CHIP_IDS: Tuple[Tuple[str, str], ...] = (
    ("ACH10", "chip.sorcery"),
    ("ACH11", "chip.pyromancy"),
    ("ACH12", "chip.miracle"),
    ("ACH13", "chip.ring"),
    ("ACH14", "chip.gesture"),
)


def collectible_chips() -> Tuple[Tuple[str, str], ...]:
    return tuple((ach_id, t(key)) for ach_id, key in COLLECTIBLE_CHIP_IDS)


COLLECTIBLE_CHIPS = COLLECTIBLE_CHIP_IDS

WINDOW_ALPHAS: Tuple[float, ...] = (0.96, 0.88, 0.78)
MINI_LOGICAL_WIDTH = 344


def display_name(status: AchievementStatus) -> str:
    return status_name(status)


def display_desc(status: AchievementStatus) -> str:
    return status_desc(status)


def ng_badge_text(ng_cycle: int) -> str:
    return ng_badge(ng_cycle)


def truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"
