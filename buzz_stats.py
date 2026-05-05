#!/usr/bin/env python3
import argparse
import json
import logging
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _setup_logging(verbose: bool, log_path: Path) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_path, encoding="utf-8"),
    ]
    logging.basicConfig(level=level, format=fmt, handlers=handlers)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _load_input(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"Input file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"Invalid JSON in {path}: {e}")
    if "movies" not in data or not data["movies"]:
        sys.exit("Input must contain a non-empty 'movies' list.")
    return data


def _run_folder(output_dir: Path, release_week: str, run_label: str) -> Path:
    folder_name = f"{release_week}_{run_label}" if run_label else release_week
    folder = output_dir / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description="FilmyCircle Buzz Stats — YouTube pulse for weekly releases")
    parser.add_argument("--input", required=True, type=Path, help="Path to movies.json")
    parser.add_argument("--output-dir", type=Path, default=Path("runs"), help="Root output directory")
    parser.add_argument("--api-key", help="YouTube Data API key (overrides YOUTUBE_API_KEY env var)")
    parser.add_argument("--cache-only", action="store_true", help="Skip API calls, use cached raw data")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    # Create a temporary run folder just for the log file
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tmp_log = args.output_dir / "buzz_stats.log"
    _setup_logging(args.verbose, tmp_log)
    log = logging.getLogger("buzz_stats")

    # Load input
    input_data = _load_input(args.input)
    movies = input_data["movies"]
    release_week = input_data.get("release_week", date.today().isoformat())
    run_label = input_data.get("run_label", "")
    lookback_days = int(input_data.get("lookback_days", 21))

    # Create run folder
    run_dir = _run_folder(args.output_dir, release_week, run_label)
    # Move log into run folder
    log_path = run_dir / "run.log"
    _setup_logging(args.verbose, log_path)
    log = logging.getLogger("buzz_stats")
    log.info("Run folder: %s", run_dir)

    # Save copy of input
    (run_dir / "input.json").write_text(
        json.dumps(input_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Date window
    today = date.today()
    search_end = today.isoformat()
    search_start = (today - timedelta(days=lookback_days)).isoformat()
    published_after = f"{search_start}T00:00:00Z"

    # Lazy imports (after logging is set up)
    from analyzers.aggregator import aggregate_movie_stats
    from analyzers.comparator import compare_movies
    from analyzers.tier_calculator import assign_relative_tiers, assign_absolute_tier
    from output.card_renderer import render_movie_card
    from output.comparison_renderer import render_comparison_report
    from output.csv_writer import write_comparison_csv, write_categorized_csv
    from output.json_writer import write_stats_json, write_comparison_json
    from output.image_renderer import render_card_to_jpg, render_report_to_jpg

    raw_dir = run_dir / "raw"
    stats_dir = run_dir / "stats"
    cards_dir = run_dir / "cards"
    images_dir = run_dir / "images"
    for d in (raw_dir, stats_dir, cards_dir, images_dir):
        d.mkdir(exist_ok=True)

    # Fetch or load videos
    all_stats: list[dict] = []

    if not args.cache_only:
        from config.settings import YOUTUBE_API_KEY
        from sources.youtube import YouTubeClient, QuotaTracker, fetch_movie_videos

        api_key = args.api_key or YOUTUBE_API_KEY
        if not api_key:
            sys.exit("No YouTube API key. Set YOUTUBE_API_KEY in .env or pass --api-key.")

        quota = QuotaTracker()
        client = YouTubeClient(api_key, quota)

    for movie in movies:
        title = movie["title"]
        slug = _slugify(title)
        raw_path = raw_dir / f"{slug}_youtube_raw.json"

        try:
            if args.cache_only:
                from sources.youtube import load_cached_videos
                videos = load_cached_videos(raw_path)
            else:
                videos = fetch_movie_videos(client, movie, published_after, raw_path)
        except FileNotFoundError as e:
            log.error("Cache missing for %s: %s — skipping", title, e)
            continue
        except Exception as e:
            log.error("Failed to fetch data for %s: %s — skipping", title, e)
            continue

        stats = aggregate_movie_stats(movie, videos, lookback_days, search_start, search_end)
        all_stats.append(stats)

        write_categorized_csv(stats, stats_dir / f"{slug}_videos.csv")
        stats_without_videos = {k: v for k, v in stats.items() if k != "videos"}
        write_stats_json(stats_without_videos, stats_dir / f"{slug}_stats.json")

    if not all_stats:
        log.error("No stats generated — aborting.")
        sys.exit(1)

    # Tiers
    if len(all_stats) == 1:
        assign_absolute_tier(all_stats[0])
    else:
        assign_relative_tiers(all_stats)

    # Comparison
    comparison = compare_movies(all_stats)
    write_comparison_json(comparison, run_dir / "comparison.json")
    write_comparison_csv(comparison, run_dir / "comparison.csv")

    # Render cards
    movie_meta_by_title = {m["title"]: m for m in movies}
    card_jpgs: list[Path] = []
    for stats in all_stats:
        movie = movie_meta_by_title[stats["movie"]]
        slug = _slugify(stats["movie"])
        html = render_movie_card(stats, movie, today)
        card_path = cards_dir / f"{slug}.html"
        card_path.write_text(html, encoding="utf-8")
        log.info("Card HTML written: %s", card_path)
        jpg_path = images_dir / f"{slug}.jpg"
        try:
            render_card_to_jpg(card_path, jpg_path)
            card_jpgs.append(jpg_path)
        except Exception as e:
            log.error("Image render failed for %s: %s", slug, e)

    # Comparison report
    report_html = render_comparison_report(comparison, all_stats, movies, today, release_week)
    report_path = run_dir / "comparison_report.html"
    report_path.write_text(report_html, encoding="utf-8")
    log.info("Comparison report HTML written: %s", report_path)
    report_jpg = images_dir / "comparison_report.jpg"
    try:
        render_report_to_jpg(report_path, report_jpg)
    except Exception as e:
        log.error("Image render failed for comparison report: %s", e)
        report_jpg = None

    if not args.cache_only:
        log.info("Quota summary: %s", quota.summary())

    log.info("Done. Output in %s", run_dir)
    print(f"\nDone. Output in: {run_dir}")
    print(f"  Cards (HTML): {cards_dir}/")
    print(f"  Card images:  {images_dir}/")
    if card_jpgs:
        for p in card_jpgs:
            print(f"    {p.name}")
    if report_jpg:
        print(f"  Report image: {report_jpg}")
    print(f"  Report HTML:  {report_path}")
    print(f"  CSV:          {run_dir / 'comparison.csv'}")


if __name__ == "__main__":
    main()
