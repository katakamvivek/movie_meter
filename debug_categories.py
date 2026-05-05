#!/usr/bin/env python3
"""Debug script: print category assigned to every video in a raw cache file."""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config.categories import categorize_video

raw_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("runs/2026-04-30_april-30-friday/raw/kara_youtube_raw.json")
official_channels = sys.argv[2].split(",") if len(sys.argv) > 2 else []
trailer_id = sys.argv[3] if len(sys.argv) > 3 else None

# Load movie config to get hashtags for movie context check
input_data = json.loads(Path("sample_input/movies.json").read_text(encoding="utf-8"))
movie = next((m for m in input_data["movies"] if raw_path.stem.startswith(m["title"].lower())), input_data["movies"][0])
hashtags = movie.get("hashtags", [])
filter_keywords = [kw.lower() for kw in movie.get("filter_keywords", [])]

videos = json.loads(raw_path.read_text(encoding="utf-8"))

# Apply same pre-filter as aggregator
if filter_keywords:
    before = len(videos)
    videos = [v for v in videos if any(kw in v["title"].lower() for kw in filter_keywords)]
    print(f"Pre-filter: {before} -> {len(videos)} videos ({before - len(videos)} excluded)\n")

by_cat = defaultdict(list)

for v in videos:
    cat = categorize_video(v, official_channels, trailer_id, filter_keywords)
    by_cat[cat].append(v)

order = ["official_trailer", "teaser", "director_interview", "cast_interview",
         "audio_launch", "reaction", "review", "behind_the_scenes", "other"]

for cat in order:
    items = by_cat.get(cat, [])
    if not items:
        continue
    total_views = sum(v["views"] for v in items)
    print(f"\n{'='*60}")
    print(f"[{cat.upper()}]  {len(items)} videos  |  {total_views:,} total views")
    print(f"{'='*60}")
    for v in sorted(items, key=lambda x: -x["views"]):
        title = v['title'][:80].encode("ascii", "replace").decode("ascii")
        print(f"  {v['views']:>12,}  {title}")
