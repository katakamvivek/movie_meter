import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, parse_qs

from config.categories import CATEGORY_RULES, categorize_video

log = logging.getLogger(__name__)

ALL_CATEGORIES = [r["name"] for r in CATEGORY_RULES]


def _extract_video_id(url: str) -> Optional[str]:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.hostname in ("youtu.be",):
        return parsed.path.lstrip("/")
    qs = parse_qs(parsed.query)
    return qs.get("v", [None])[0]


def aggregate_movie_stats(
    movie: dict,
    videos: list[dict],
    lookback_days: int,
    search_window_start: str,
    search_window_end: str,
) -> dict:
    official_channels: list[str] = movie.get("official_channels", [])
    trailer_url: str = movie.get("official_trailer_url", "")
    trailer_video_id = _extract_video_id(trailer_url)

    # Build filter keywords (lowercased) for title matching during categorization
    filter_keywords: list[str] = [kw.lower() for kw in movie.get("filter_keywords", [])]

    # Drop videos whose title doesn't contain any filter keyword
    if filter_keywords:
        before = len(videos)
        videos = [
            v for v in videos
            if any(kw in v["title"].lower() for kw in filter_keywords)
        ]
        dropped = before - len(videos)
        if dropped:
            log.info("Excluded %d videos with no filter keyword in title for %s (%d remaining)", dropped, movie["title"], len(videos))

    # Categorize all videos
    categorized: list[tuple[dict, str]] = []
    for v in videos:
        cat = categorize_video(v, official_channels, trailer_video_id, filter_keywords)
        categorized.append((v, cat))
        log.debug("  [%s] %s — %s", cat, v["id"], v["title"][:60])

    # Headline metrics
    total_views = sum(v["views"] for v, _ in categorized)
    total_likes = sum(v["likes"] for v, _ in categorized)
    total_comments = sum(v["comments"] for v, _ in categorized)

    # Category breakdown
    categories: dict[str, dict] = {
        cat: {"count": 0, "views": 0, "likes": 0}
        for cat in ALL_CATEGORIES
    }
    for v, cat in categorized:
        categories[cat]["count"] += 1
        categories[cat]["views"] += v["views"]
        categories[cat]["likes"] += v["likes"]

    # Identify trailer
    trailer_info: Optional[dict] = None
    trailer_vid = next(
        (v for v, cat in categorized if cat == "official_trailer"), None
    )
    if trailer_vid:
        trailer_info = {
            "video_id": trailer_vid["id"],
            "title": trailer_vid["title"],
            "views": trailer_vid["views"],
            "likes": trailer_vid["likes"],
            "comments": trailer_vid["comments"],
            "channel": trailer_vid["channel_title"],
            "url": trailer_url or f"https://youtube.com/watch?v={trailer_vid['id']}",
            "published_at": trailer_vid["published_at"],
        }

    # Metadata
    unique_channels = len({v["channel_title"] for v, _ in categorized})
    official_count = sum(
        1 for v, _ in categorized
        if any(oc.lower() in v["channel_title"].lower() for oc in official_channels)
    )

    videos_list = [
        {
            "category": cat,
            "video_id": v["id"],
            "title": v["title"],
            "channel": v["channel_title"],
            "views": v["views"],
            "likes": v["likes"],
            "comments": v["comments"],
            "published_at": v["published_at"],
            "url": f"https://youtube.com/watch?v={v['id']}",
        }
        for v, cat in sorted(categorized, key=lambda x: -x[0]["views"])
    ]

    stats = {
        "movie": movie["title"],
        "headline": {
            "total_videos": len(videos),
            "total_views": total_views,
            "total_likes": total_likes,
            "total_comments": total_comments,
        },
        "trailer": trailer_info,
        "categories": categories,
        "metadata": {
            "search_window_start": search_window_start,
            "search_window_end": search_window_end,
            "videos_in_window": len(videos),
            "trailer_outside_window": False,
            "unique_channels": unique_channels,
            "official_channel_video_count": official_count,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        },
        "videos": videos_list,
    }

    log.info(
        "%s — %d videos, %s views, %s likes",
        movie["title"], len(videos), f"{total_views:,}", f"{total_likes:,}",
    )
    return stats
