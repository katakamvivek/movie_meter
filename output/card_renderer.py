import logging
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from config.settings import OVERLAY_STRENGTHS, COMPACT_NUMBER_THRESHOLDS

log = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=False)

CATEGORY_LABELS = {
    "official_trailer":  "Official Trailer",
    "teaser":            "Teaser",
    "song":              "Songs",
    "director_interview":"Director Interviews",
    "cast_interview":    "Cast Interviews",
    "reaction":          "Reactions",
    "review":            "Reviews",
    "behind_the_scenes": "Behind the Scenes",
    "other":             "Other",
}


def format_compact(n: int) -> str:
    for threshold, divisor, suffix, decimals in COMPACT_NUMBER_THRESHOLDS:
        if n >= threshold:
            val = n / divisor
            if decimals == 0:
                return f"{int(round(val))}{suffix}"
            return f"{val:.{decimals}f}{suffix}"
    return f"{n:,}"


def _fmt_date(d: date) -> str:
    return f"{d.day} {d.strftime('%b %Y')}"


def _release_date_display(iso_date: str) -> str:
    try:
        return _fmt_date(date.fromisoformat(iso_date))
    except ValueError:
        return iso_date


def _days_to_release(iso_date: str) -> int:
    try:
        release = date.fromisoformat(iso_date)
        delta = (release - date.today()).days
        return max(delta, 0)
    except ValueError:
        return 0


def render_movie_card(stats: dict, movie: dict, run_date: date) -> str:
    overlay_key = movie.get("overlay_strength", "normal")
    overlay = OVERLAY_STRENGTHS.get(overlay_key, OVERLAY_STRENGTHS["normal"])

    headline = stats["headline"]
    headline_metrics = [
        {"label": "Videos",   "value": format_compact(headline["total_videos"])},
        {"label": "Views",    "value": format_compact(headline["total_views"])},
        {"label": "Likes",    "value": format_compact(headline["total_likes"])},
        {"label": "Comments", "value": format_compact(headline["total_comments"])},
    ]

    # Merge director and cast interviews into one row
    cats = stats["categories"]
    merged = dict(cats)
    director = cats.get("director_interview", {})
    cast = cats.get("cast_interview", {})
    merged["interviews"] = {
        "count": director.get("count", 0) + cast.get("count", 0),
        "views": director.get("views", 0) + cast.get("views", 0),
    }

    display_order = [
        ("official_trailer",  "Official Trailer"),
        ("teaser",            "Teaser"),
        ("interviews",        "Interviews"),
        ("audio_launch",      "Audio Launch & Events"),
        ("reaction",          "Reactions"),
        ("review",            "Reviews"),
        ("behind_the_scenes", "Behind the Scenes"),
        ("other",             "Other"),
    ]

    breakdown_rows = []
    for cat, label in display_order:
        cat_data = merged.get(cat, {})
        count = cat_data.get("count", 0)
        views = cat_data.get("views", 0)
        if count == 0:
            continue
        breakdown_rows.append({
            "label": label,
            "value": f"{count} video{'s' if count != 1 else ''} · {format_compact(views)} views",
        })

    tier_label = stats.get("tier", "Building buzz")
    tier_color = stats.get("tier_color", "#5F5E5A")

    release_date_str = movie.get("release_date", "")
    run_date_display = _fmt_date(run_date)

    template = _env.get_template("movie_card.html")
    html = template.render(
        movie={
            "title": movie["title"],
            "language": movie.get("language", ""),
            "genre": movie.get("genre", ""),
            "poster_url": movie.get("poster_url", ""),
            "release_date_display": _release_date_display(release_date_str),
        },
        overlay=overlay,
        tier={"label": tier_label, "color": tier_color},
        headline_metrics=headline_metrics,
        breakdown_rows=breakdown_rows,
        lookback_days=stats["metadata"].get("search_window_start", ""),
        run_date_display=run_date_display,
        days_to_release=_days_to_release(release_date_str),
    )
    log.info("Rendered card for %s", movie["title"])
    return html
