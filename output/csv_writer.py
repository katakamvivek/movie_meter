import csv
import logging
from pathlib import Path

log = logging.getLogger(__name__)

METRICS = ["total_views", "total_videos", "total_likes", "total_comments"]
METRIC_LABELS = {
    "total_views":    "Total Views",
    "total_videos":   "Total Videos",
    "total_likes":    "Total Likes",
    "total_comments": "Total Comments",
}


def write_categorized_csv(stats: dict, path: Path) -> None:
    fieldnames = ["category", "title", "channel", "views", "likes", "comments", "published_at", "url", "video_id"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(stats.get("videos", []))
    log.info("Categorized CSV written to %s", path)


def write_comparison_csv(comparison: dict, path: Path) -> None:
    ranked = comparison["rankings"]["total_views"]
    rows = []
    for movie in ranked:
        row = {"Film": movie}
        for metric in METRICS:
            row[METRIC_LABELS[metric]] = comparison["metrics"][metric]["values"].get(movie, 0)
            row[f"{METRIC_LABELS[metric]} Rank"] = comparison["metrics"][metric]["ranks"].get(movie, "")
            sov = comparison["metrics"][metric]["share_of_voice"].get(movie, 0.0)
            row[f"{METRIC_LABELS[metric]} Share"] = f"{sov:.1%}"
        rows.append(row)

    fieldnames = ["Film"] + [
        col
        for metric in METRICS
        for col in (METRIC_LABELS[metric], f"{METRIC_LABELS[metric]} Rank", f"{METRIC_LABELS[metric]} Share")
    ]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    log.info("CSV written to %s", path)
