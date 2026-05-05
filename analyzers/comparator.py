import logging

log = logging.getLogger(__name__)

COMPARISON_METRICS = ["total_views", "total_videos", "total_likes", "total_comments"]


def compare_movies(all_stats: list[dict]) -> dict:
    metrics: dict[str, dict] = {}

    for metric in COMPARISON_METRICS:
        values = {s["movie"]: s["headline"][metric] for s in all_stats}
        total = sum(values.values())

        ranked = sorted(values.items(), key=lambda x: x[1], reverse=True)
        ranks = {movie: rank + 1 for rank, (movie, _) in enumerate(ranked)}
        leader = ranked[0][0]

        share_of_voice = {
            movie: round(val / total, 4) if total > 0 else 0.0
            for movie, val in values.items()
        }

        leader_val = ranked[0][1]
        second_val = ranked[1][1] if len(ranked) > 1 else leader_val
        ratio = round(leader_val / second_val, 2) if second_val > 0 else None

        metrics[metric] = {
            "leader": leader,
            "values": values,
            "ranks": ranks,
            "share_of_voice": share_of_voice,
            "leader_ratio_to_second": ratio,
        }
        log.info("Metric %s — leader: %s (%s)", metric, leader, f"{leader_val:,}")

    rankings = {
        metric: [movie for movie, _ in sorted(metrics[metric]["values"].items(), key=lambda x: x[1], reverse=True)]
        for metric in COMPARISON_METRICS
    }

    return {"metrics": metrics, "rankings": rankings}
