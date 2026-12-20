"""Bridge between DS3 achievement gaps and farmable covenant offerings."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .drop.item_lot import COVENANT_BY_KEY, COVENANT_ITEMS, CovenantItem
from .guide.localize import collectible_name, covenant_item_name
from .guide.catalog import COLLECTIBLES_BY_CATEGORY
from .guide.tracker import AchievementStatus, GuideReport
from .i18n import t


@dataclass(frozen=True)
class CovenantRewardLink:
    item_id: int
    ach_id: str
    covenant_key: str
    covenant_name_zh: str
    required_count: int
    reward_name_zh: str
    note_zh: str = ""


# Exact mapping of base-game achievement collectibles that require covenant offerings.
COVENANT_REWARD_LINKS: Tuple[CovenantRewardLink, ...] = (
    CovenantRewardLink(
        item_id=0x20004F6A,
        ach_id="ACH13",
        covenant_key="concord",
        covenant_name_zh="暗月之剑",
        required_count=10,
        reward_name_zh="暗月戒指",
    ),
    CovenantRewardLink(
        item_id=0x4036CB58,
        ach_id="ACH12",
        covenant_key="concord",
        covenant_name_zh="暗月之剑",
        required_count=30,
        reward_name_zh="暗月光剑",
    ),
    CovenantRewardLink(
        item_id=0x4025B070,
        ach_id="ACH11",
        covenant_key="shackle",
        covenant_name_zh="累积者",
        required_count=30,
        reward_name_zh="温暖的火",
    ),
    CovenantRewardLink(
        item_id=0x40365DF8,
        ach_id="ACH12",
        covenant_key="sunlight",
        covenant_name_zh="太阳战士",
        required_count=10,
        reward_name_zh="金石之誓",
    ),
    CovenantRewardLink(
        item_id=0x40362F18,
        ach_id="ACH12",
        covenant_key="sunlight",
        covenant_name_zh="太阳战士",
        required_count=30,
        reward_name_zh="巨雷枪",
    ),
    CovenantRewardLink(
        item_id=0x20004EDE,
        ach_id="ACH13",
        covenant_key="swordgrass",
        covenant_name_zh="法兰守卫",
        required_count=30,
        reward_name_zh="狼戒指",
    ),
    CovenantRewardLink(
        item_id=0x4013F948,
        ach_id="ACH10",
        covenant_key="dregs",
        covenant_name_zh="吞噬神明的守护人",
        required_count=10,
        reward_name_zh="强力幽邃灵魂",
    ),
    CovenantRewardLink(
        item_id=0x20005064,
        ach_id="ACH13",
        covenant_key="tongue",
        covenant_name_zh="罗莎莉亚的指头",
        required_count=10,
        reward_name_zh="遮蔽戒指",
    ),
    CovenantRewardLink(
        item_id=0x40002335,
        ach_id="ACH14",
        covenant_key="tongue",
        covenant_name_zh="罗莎莉亚的指头",
        required_count=1,
        reward_name_zh="郑重鞠躬",
        note_zh="献上 1 个发青舌头后，在击败深渊监视者前召唤海泽尔获得。",
    ),
)

LINK_BY_ITEM_ID: Dict[int, CovenantRewardLink] = {link.item_id: link for link in COVENANT_REWARD_LINKS}

COVENANT_DISCOVERY_ACH_IDS = {
    "ACH17",
    "ACH18",
    "ACH19",
    "ACH20",
    "ACH21",
    "ACH22",
    "ACH23",
    "ACH24",
}

COVENANT_REWARD_ACH_IDS = {link.ach_id for link in COVENANT_REWARD_LINKS}


@dataclass
class CovenantNeed:
    item: CovenantItem
    all_rewards: List[CovenantRewardLink] = field(default_factory=list)
    missing_rewards: List[CovenantRewardLink] = field(default_factory=list)
    required_count: int = 0
    is_dlc_only: bool = False

    @property
    def needed_for_achievement(self) -> bool:
        return bool(self.missing_rewards)

    @property
    def badge_text(self) -> str:
        if self.is_dlc_only:
            return t("link.dlc")
        if self.missing_rewards:
            names = "、".join(_reward_display_name(r) for r in self.missing_rewards)
            return t("link.need", n=self.required_count, names=names)
        return t("link.done")


def link_for_item(item_id: int) -> Optional[CovenantRewardLink]:
    return LINK_BY_ITEM_ID.get(item_id)


def is_covenant_related_achievement(ach_id: str) -> bool:
    return ach_id in COVENANT_DISCOVERY_ACH_IDS or ach_id in COVENANT_REWARD_ACH_IDS


def analyze_covenant_needs(report: Optional[GuideReport]) -> Dict[str, CovenantNeed]:
    """Compute which covenant offerings are still needed for unfinished achievements."""
    by_ach: Dict[str, AchievementStatus] = {}
    if report:
        by_ach = {st.definition.ach_id: st for st in report.achievements}

    rewards_by_key: Dict[str, List[CovenantRewardLink]] = {c.key: [] for c in COVENANT_ITEMS}
    for link in COVENANT_REWARD_LINKS:
        rewards_by_key.setdefault(link.covenant_key, []).append(link)

    result: Dict[str, CovenantNeed] = {}
    for cov in COVENANT_ITEMS:
        links = rewards_by_key.get(cov.key, [])
        if not links:
            result[cov.key] = CovenantNeed(item=cov, is_dlc_only=True)
            continue

        missing: List[CovenantRewardLink] = []
        if report is not None:
            for link in links:
                st = by_ach.get(link.ach_id)
                if st is None:
                    continue
                # Only treat as blocking an achievement when the achievement is not yet unlocked
                # and the reward item is missing in the current character's save.
                if st.unlocked:
                    continue
                missing_ids = {row.item.item_id for row in st.missing}
                if link.item_id in missing_ids:
                    missing.append(link)

        req_count = max((r.required_count for r in missing), default=0)
        result[cov.key] = CovenantNeed(
            item=cov,
            all_rewards=links,
            missing_rewards=missing,
            required_count=req_count,
            is_dlc_only=False,
        )
    return result


def recommended_covenant_keys(report: Optional[GuideReport]) -> List[str]:
    """Return covenant keys that directly unblock remaining achievement gaps."""
    needs = analyze_covenant_needs(report)
    return [cov.key for cov in COVENANT_ITEMS if needs[cov.key].needed_for_achievement]


def _reward_display_name(link: CovenantRewardLink) -> str:
    for group in COLLECTIBLES_BY_CATEGORY.values():
        for item in group:
            if item.item_id == link.item_id:
                return collectible_name(item)
    return link.reward_name_zh


def covenant_offering_name(covenant_key: str) -> str:
    cov = COVENANT_BY_KEY.get(covenant_key)
    return covenant_item_name(cov) if cov else covenant_key
