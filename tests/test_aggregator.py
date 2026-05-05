import json
from pathlib import Path
from analyzers.aggregator import aggregate_movie_stats

FIXTURES = Path(__file__).parent / "fixtures" / "sample_videos.json"

MOVIE = {
    "title": "Kara",
    "release_date": "2026-04-30",
    "language": "Tamil",
    "genre": "Action thriller",
    "poster_url": "https://example.com/kara.jpg",
    "hashtags": ["#Kara"],
    "youtube_queries": ["Kara Tamil trailer"],
    "official_channels": ["U1 Records"],
    "official_trailer_url": "https://www.youtube.com/watch?v=trailer001",
    "overlay_strength": "normal",
}


def load_videos() -> list[dict]:
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


def test_headline_counts():
    videos = load_videos()
    stats = aggregate_movie_stats(MOVIE, videos, 21, "2026-04-07", "2026-04-28")
    assert stats["headline"]["total_videos"] == len(videos)


def test_headline_views_sum():
    videos = load_videos()
    stats = aggregate_movie_stats(MOVIE, videos, 21, "2026-04-07", "2026-04-28")
    expected = sum(v["views"] for v in videos)
    assert stats["headline"]["total_views"] == expected


def test_official_trailer_identified():
    videos = load_videos()
    stats = aggregate_movie_stats(MOVIE, videos, 21, "2026-04-07", "2026-04-28")
    assert stats["trailer"] is not None
    assert stats["trailer"]["video_id"] == "trailer001"
    assert stats["trailer"]["views"] == 12_000_000


def test_category_counts():
    videos = load_videos()
    stats = aggregate_movie_stats(MOVIE, videos, 21, "2026-04-07", "2026-04-28")
    cats = stats["categories"]
    assert cats["official_trailer"]["count"] == 1
    assert cats["song"]["count"] == 2
    assert cats["reaction"]["count"] == 2
    assert cats["review"]["count"] == 1
    assert cats["director_interview"]["count"] == 1
    assert cats["cast_interview"]["count"] == 1
    assert cats["behind_the_scenes"]["count"] == 1
    assert cats["other"]["count"] == 1


def test_metadata_unique_channels():
    videos = load_videos()
    stats = aggregate_movie_stats(MOVIE, videos, 21, "2026-04-07", "2026-04-28")
    channels = {v["channel_title"] for v in videos}
    assert stats["metadata"]["unique_channels"] == len(channels)


def test_no_videos():
    stats = aggregate_movie_stats(MOVIE, [], 21, "2026-04-07", "2026-04-28")
    assert stats["headline"]["total_videos"] == 0
    assert stats["headline"]["total_views"] == 0
    assert stats["trailer"] is None
