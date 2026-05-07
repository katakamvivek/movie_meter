import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, parse_qs

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import (
    YOUTUBE_API_DAILY_QUOTA,
    YOUTUBE_SEARCH_COST,
    YOUTUBE_VIDEO_LIST_COST,
    QUOTA_WARNING_THRESHOLD,
    DEFAULT_MAX_RESULTS_PER_QUERY,
    RETRY_MAX_ATTEMPTS,
    RETRY_INITIAL_DELAY_SECONDS,
    RETRY_BACKOFF_MULTIPLIER,
)

log = logging.getLogger(__name__)


class QuotaExceeded(Exception):
    pass


class QuotaTracker:
    def __init__(self, daily_limit: int = YOUTUBE_API_DAILY_QUOTA) -> None:
        self.daily_limit = daily_limit
        self.used = 0
        self.calls: list[dict] = []

    def consume(self, units: int, operation: str) -> None:
        self.used += units
        self.calls.append({"op": operation, "units": units, "ts": datetime.now(timezone.utc).isoformat()})
        if self.used > self.daily_limit * QUOTA_WARNING_THRESHOLD:
            log.warning("Quota at %.0f%% — %d/%d units used", (self.used / self.daily_limit) * 100, self.used, self.daily_limit)
        if self.used > self.daily_limit:
            raise QuotaExceeded(f"Daily quota exceeded: {self.used}/{self.daily_limit}")

    def summary(self) -> str:
        return f"{self.used}/{self.daily_limit} units consumed across {len(self.calls)} calls"


def _parse_duration(iso_duration: str) -> int:
    import re
    match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', iso_duration)
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def _extract_video_id(url: str) -> Optional[str]:
    parsed = urlparse(url)
    if parsed.hostname in ("youtu.be",):
        return parsed.path.lstrip("/")
    qs = parse_qs(parsed.query)
    return qs.get("v", [None])[0]


def _with_retry(fn, *args, **kwargs):
    delay = RETRY_INITIAL_DELAY_SECONDS
    for attempt in range(1, RETRY_MAX_ATTEMPTS + 1):
        try:
            return fn(*args, **kwargs)
        except HttpError as e:
            status = e.resp.status
            if status == 403 and b"quotaExceeded" in e.content:
                raise QuotaExceeded("YouTube quota exceeded (HTTP 403)") from e
            if status in (429, 500, 503) and attempt < RETRY_MAX_ATTEMPTS:
                log.warning("HTTP %d on attempt %d/%d — retrying in %.1fs", status, attempt, RETRY_MAX_ATTEMPTS, delay)
                time.sleep(delay)
                delay *= RETRY_BACKOFF_MULTIPLIER
            else:
                raise
    return None  # unreachable


class YouTubeClient:
    def __init__(self, api_key: str, quota_tracker: Optional[QuotaTracker] = None) -> None:
        self._service = build("youtube", "v3", developerKey=api_key)
        self.quota = quota_tracker or QuotaTracker()

    def get_video_by_url(self, url: str) -> Optional[dict]:
        video_id = _extract_video_id(url)
        if not video_id:
            log.warning("Could not extract video ID from URL: %s", url)
            return None
        results = self._fetch_video_details([video_id])
        return results[0] if results else None

    def search_videos(
        self,
        query: str,
        published_after: str,
        max_results: int = DEFAULT_MAX_RESULTS_PER_QUERY,
        order: str = "viewCount",
    ) -> list[dict]:
        log.debug("Search [%s]: %r (publishedAfter=%s)", order, query, published_after)
        self.quota.consume(YOUTUBE_SEARCH_COST, f"search[{order}]:{query[:40]}")

        def _call():
            return (
                self._service.search()
                .list(
                    q=query,
                    part="id,snippet",
                    type="video",
                    publishedAfter=published_after,
                    order=order,
                    maxResults=max_results,
                    regionCode="IN",
                )
                .execute()
            )

        response = _with_retry(_call)
        items = response.get("items", [])
        videos = []
        for item in items:
            if item.get("id", {}).get("kind") != "youtube#video":
                continue
            videos.append({
                "id": item["id"]["videoId"],
                "title": item["snippet"]["title"],
                "channel_title": item["snippet"]["channelTitle"],
                "published_at": item["snippet"]["publishedAt"],
                "views": 0,
                "likes": 0,
                "comments": 0,
            })
        log.debug("Search returned %d videos for %r", len(videos), query)
        return videos

    def fetch_statistics(self, videos: list[dict]) -> list[dict]:
        if not videos:
            return []
        video_ids = [v["id"] for v in videos]
        details = {v["id"]: v for v in self._fetch_video_details(video_ids)}
        for v in videos:
            if v["id"] in details:
                v.update(details[v["id"]])
        return videos

    def _fetch_video_details(self, video_ids: list[str]) -> list[dict]:
        results = []
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i:i + 50]
            self.quota.consume(YOUTUBE_VIDEO_LIST_COST * len(batch), f"videos.list batch {i//50+1}")

            def _call(b=batch):
                return (
                    self._service.videos()
                    .list(part="snippet,statistics,contentDetails", id=",".join(b))
                    .execute()
                )

            response = _with_retry(_call)
            for item in response.get("items", []):
                stats = item.get("statistics", {})
                snippet = item.get("snippet", {})
                duration_str = item.get("contentDetails", {}).get("duration", "")
                results.append({
                    "id": item["id"],
                    "title": snippet.get("title", ""),
                    "channel_title": snippet.get("channelTitle", ""),
                    "published_at": snippet.get("publishedAt", ""),
                    "views": int(stats.get("viewCount", 0)),
                    "likes": int(stats.get("likeCount", 0)),
                    "comments": int(stats.get("commentCount", 0)),
                    "duration_seconds": _parse_duration(duration_str),
                })
        return results


def fetch_movie_videos(
    client: YouTubeClient,
    movie: dict,
    published_after: str,
    raw_cache_path: Path,
) -> list[dict]:
    all_videos: list[dict] = []
    seen_ids: set[str] = set()

    # Always include official trailer
    trailer_url = movie.get("official_trailer_url", "")
    if trailer_url:
        trailer = client.get_video_by_url(trailer_url)
        if trailer and trailer["id"] not in seen_ids:
            all_videos.append(trailer)
            seen_ids.add(trailer["id"])
            log.info("Trailer fetched: %s (%s)", trailer["title"], trailer["id"])
        elif not trailer:
            log.warning("Could not fetch trailer for %s from %s", movie["title"], trailer_url)

    # Search queries + hashtags — two passes per term: popular first, then recent
    search_terms = movie.get("hashtags", []) + movie.get("youtube_queries", [])
    for order in ("viewCount", "date"):
        for term in search_terms:
            results = client.search_videos(term, published_after, order=order)
            for v in results:
                if v["id"] not in seen_ids:
                    all_videos.append(v)
                    seen_ids.add(v["id"])

    # Fetch full stats for all discovered videos
    all_videos = client.fetch_statistics(all_videos)

    # Official trailer always survives both filters regardless of title or duration
    trailer_id = _extract_video_id(movie.get("official_trailer_url", "") or "")

    # Filter: keep only videos whose title matches at least one filter keyword
    filter_keywords = [kw.lower() for kw in movie.get("filter_keywords", [])]
    if filter_keywords:
        before = len(all_videos)
        all_videos = [
            v for v in all_videos
            if v["id"] == trailer_id or any(kw in v["title"].lower() for kw in filter_keywords)
        ]
        dropped = before - len(all_videos)
        if dropped:
            log.info("Filtered out %d unrelated videos for %s (%d remaining)", dropped, movie["title"], len(all_videos))

    # Filter: drop shorts and videos under 2 minutes (official trailer is exempt)
    before = len(all_videos)
    all_videos = [v for v in all_videos if v["id"] == trailer_id or v.get("duration_seconds", 999) >= 120]
    dropped = before - len(all_videos)
    if dropped:
        log.info("Filtered out %d short videos (<2 min) for %s (%d remaining)", dropped, movie["title"], len(all_videos))

    # Cache raw response
    raw_cache_path.parent.mkdir(parents=True, exist_ok=True)
    raw_cache_path.write_text(json.dumps(all_videos, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Cached %d videos for %s -> %s", len(all_videos), movie["title"], raw_cache_path)

    return all_videos


def load_cached_videos(raw_cache_path: Path) -> list[dict]:
    if not raw_cache_path.exists():
        raise FileNotFoundError(f"No cache found at {raw_cache_path}")
    data = json.loads(raw_cache_path.read_text(encoding="utf-8"))
    log.info("Loaded %d cached videos from %s", len(data), raw_cache_path)
    return data
