import logging
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from output.card_renderer import format_compact

log = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=False)

METRIC_LABELS = {
    "total_views":    "Total Views",
    "total_videos":   "Total Videos",
    "total_likes":    "Total Likes",
    "total_comments": "Total Comments",
}


def _generate_narrative(comparison: dict) -> str:
    rankings = comparison["rankings"]["total_views"]
    if len(rankings) < 2:
        leader = rankings[0]
        sov = comparison["metrics"]["total_views"]["share_of_voice"].get(leader, 1.0)
        return f"{leader} is the only film tracked this week, commanding all YouTube buzz."

    leader = rankings[0]
    second = rankings[1]
    metrics = comparison["metrics"]["total_views"]
    leader_views = metrics["values"][leader]
    second_views = metrics["values"][second]
    ratio = leader_views / second_views if second_views > 0 else float("inf")
    leader_share = metrics["share_of_voice"].get(leader, 0.0)

    if ratio > 5:
        return (
            f"{leader} dominates buzz this week, commanding {leader_share:.0%} of total views "
            f"with {ratio:.1f}x more views than {second}."
        )
    elif ratio > 2:
        return (
            f"{leader} leads with {leader_share:.0%} share, ahead of {second} "
            f"by a {ratio:.1f}x margin in views."
        )
    else:
        return (
            f"{leader} narrowly edges {second}, holding {leader_share:.0%} share "
            f"with {ratio:.1f}x more views."
        )


def _bar_pct(value: int, total: int) -> int:
    if total == 0:
        return 0
    return max(2, round((value / total) * 100))


def render_comparison_report(
    comparison: dict,
    all_stats: list[dict],
    movie_metas: list[dict],
    run_date: date,
    release_week: str,
) -> str:
    stats_by_movie = {s["movie"]: s for s in all_stats}
    meta_by_title = {m["title"]: m for m in movie_metas}

    ranked_movies = comparison["rankings"]["total_views"]

    # Build ranked table rows
    table_rows = []
    for rank, movie in enumerate(ranked_movies, 1):
        s = stats_by_movie[movie]
        tier = s.get("tier", "Building buzz")
        tier_color = s.get("tier_color", "#5F5E5A")
        table_rows.append({
            "rank": rank,
            "movie": movie,
            "tier": tier,
            "tier_color": tier_color,
            "views": format_compact(s["headline"]["total_views"]),
            "videos": format_compact(s["headline"]["total_videos"]),
            "likes": format_compact(s["headline"]["total_likes"]),
            "comments": format_compact(s["headline"]["total_comments"]),
        })

    # Build share-of-voice bar charts
    charts = []
    for metric, label in METRIC_LABELS.items():
        metric_data = comparison["metrics"][metric]
        total = sum(metric_data["values"].values())
        bars = []
        for movie in ranked_movies:
            val = metric_data["values"].get(movie, 0)
            sov = metric_data["share_of_voice"].get(movie, 0.0)
            tier_color = stats_by_movie[movie].get("tier_color", "#5F5E5A")
            bars.append({
                "movie": movie,
                "value": format_compact(val),
                "pct": _bar_pct(val, total),
                "sov": f"{sov:.0%}",
                "color": tier_color,
            })
        charts.append({"label": label, "metric": metric, "bars": bars})

    narrative = _generate_narrative(comparison)

    template = _env.get_template("comparison_report.html")
    html = template.render(
        release_week=release_week,
        run_date_display=f"{run_date.day} {run_date.strftime('%b %Y')}",
        table_rows=table_rows,
        charts=charts,
        narrative=narrative,
        movie_count=len(ranked_movies),
    )
    log.info("Rendered comparison report for %d movies", len(ranked_movies))
    return html
