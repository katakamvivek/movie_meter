import logging
import math

from config.settings import TIER_THRESHOLDS, SOLO_TIER_THRESHOLDS, TIER_COLORS

log = logging.getLogger(__name__)


def calculate_raw_score(stats: dict) -> float:
    score = 0.0
    total_views = stats["headline"]["total_views"]
    if total_views > 0:
        score += math.log10(total_views) * 30

    trailer = stats.get("trailer")
    if trailer and trailer.get("views", 0) > 0:
        score += math.log10(trailer["views"]) * 20

    score += stats["headline"]["total_videos"] * 0.5
    score += stats["categories"].get("reaction", {}).get("count", 0) * 0.8
    return score


def assign_relative_tiers(all_stats: list[dict]) -> list[dict]:
    raw_scores = [calculate_raw_score(s) for s in all_stats]
    max_score = max(raw_scores) if raw_scores else 1.0

    for stats, raw in zip(all_stats, raw_scores):
        buzz_score = round((raw / max_score) * 100) if max_score > 0 else 0
        tier = _tier_from_score(buzz_score, TIER_THRESHOLDS)
        stats["buzz_score"] = buzz_score
        stats["tier"] = tier
        stats["tier_color"] = TIER_COLORS[tier]
        log.info("%s — raw=%.2f buzz=%d tier=%s", stats["movie"], raw, buzz_score, tier)

    return all_stats


def assign_absolute_tier(stats: dict) -> dict:
    total_views = stats["headline"]["total_views"]
    tier = _tier_from_score(total_views, SOLO_TIER_THRESHOLDS)
    stats["buzz_score"] = 100
    stats["tier"] = tier
    stats["tier_color"] = TIER_COLORS[tier]
    log.info("%s — absolute tier=%s (%s views)", stats["movie"], tier, f"{total_views:,}")
    return stats


def _tier_from_score(value: float, thresholds: dict) -> str:
    for label, minimum in sorted(thresholds.items(), key=lambda x: x[1], reverse=True):
        if value >= minimum:
            return label
    return "Building buzz"
