# FilmyCircle Buzz Stats

A manual Python CLI tool that fetches YouTube buzz statistics for movies releasing the same week. Generates HTML reports for publishing on FilmyCircle (filmycircle.com).

## What It Does

For each batch of 1-4 movies releasing the same week:
- Searches YouTube for videos matching the movies' hashtags and queries (last 21 days)
- Always includes the official trailer regardless of date
- Categorizes videos: trailer, songs, interviews, reactions, reviews, BTS
- Generates per-movie HTML cards with stats overlaid on the movie's poster
- Generates a comparison report ranking movies across 4 headline metrics
- Saves CSV and JSON archives for each run

## Quick Start

### 1. Setup

```bash
git clone <repo-url> filmycircle-buzz-stats
cd filmycircle-buzz-stats
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Get a YouTube API Key

1. Go to https://console.cloud.google.com/
2. Create a new project (or use existing)
3. Enable YouTube Data API v3
4. Create credentials → API key
5. Restrict the key to YouTube Data API v3 only

### 3. Configure

```bash
cp .env.example .env
# Edit .env and paste your API key
echo "YOUTUBE_API_KEY=your_key_here" > .env
```

### 4. Prepare Input

Edit `sample_input/movies.json` for the upcoming Friday's releases. For each movie:
- Title, language, genre, release date
- Poster URL (from Google Images, see image guidelines below)
- Hashtags (the official ones)
- YouTube search queries (variations of "<movie> trailer", "<movie> song", etc.)
- Official channel names
- Official trailer YouTube URL

### 5. Run

```bash
python buzz_stats.py --input sample_input/movies.json
```

Output appears in `runs/[date]_[label]/` with all HTML cards, comparison report, CSV, and JSON.

### 6. Publish

Open the generated HTML files. Copy each `cards/[movie].html` content into the relevant FilmyCircle WordPress movie page. Copy `comparison_report.html` into a new weekly buzz post.

## CLI Arguments

```
python buzz_stats.py [-h] --input INPUT [--output-dir OUTPUT_DIR]
                     [--api-key API_KEY] [--cache-only] [--verbose]

Required:
  --input INPUT             Path to movies.json

Optional:
  --output-dir OUTPUT_DIR   Output folder root (default: runs/)
  --api-key API_KEY         YouTube API key (overrides env var)
  --cache-only              Skip API calls, regenerate from cached raw data
  --verbose                 Enable DEBUG logging
```

## Image Selection Guidelines

When picking a poster URL for the card background:

1. Use **landscape** (horizontal) images, not vertical posters
2. Minimum **1280px wide** for crisp rendering
3. Prefer **dark/cinematic** images — bright posters need overlay_strength: "strong"
4. Subject should be in the **upper portion** (stats overlay covers lower 60%)
5. File size **under 500KB** for page load speed
6. Search Google Images with "movie title banner" or "movie title wallpaper"
7. Click "Tools → Size → Large" to filter results
8. Right-click image → "Copy image address" to get direct URL

## Cost

The tool uses YouTube Data API v3 free quota (10,000 units/day). Typical usage:
- 4 movies × 7 search queries = ~2,800 quota units per run
- Comfortable headroom for retries and re-runs
- $0 ongoing cost

## Output Files

```
runs/2026-04-30_april-30-friday/
├── input.json                  Copy of input
├── run.log                     Full execution log
├── raw/
│   └── kara_youtube_raw.json   Cached API responses
├── stats/
│   └── kara_stats.json         Computed per-movie stats
├── cards/
│   └── kara.html               HTML card to paste into WordPress
├── comparison.json             Cross-movie comparison data
├── comparison.csv              Spreadsheet view
└── comparison_report.html      Weekly roundup HTML
```

## What's Tracked Per Movie

Headline metrics (4 shown on card):
- Total videos in 21-day window
- Total views across all videos
- Total likes across all videos
- Total comments across all videos

Breakdown (shown on card):
- Official trailer (views, likes)
- Songs (count, views)
- Cast interviews (count, views)
- Director interviews (count, views)
- Reactions and reviews (count, views)

Comparison report (4 metrics across all movies in batch):
- Total videos
- Total views
- Total likes
- Total comments

Ranks, share-of-voice percentages, and leader-to-second ratios for each metric.

## Troubleshooting

**"YOUTUBE_API_KEY not set"**
Make sure `.env` exists and contains the key, or pass `--api-key` directly.

**"Quota exceeded"**
You've used all 10,000 daily units. Wait until midnight Pacific Time for reset, or use `--cache-only` to regenerate output from cached raw data.

**"Trailer URL not found"**
Verify the YouTube URL is publicly accessible and not region-locked. The script logs a warning and continues without the trailer override; the card will fall back to a search-result trailer if any.

**Card image not showing**
Some image URLs (especially from Pinterest, Wikipedia mobile, Google CDN) block hot-linking. Try a different source. Best stability: download the image and host it on FilmyCircle's own media library.

**Bright image makes stats hard to read**
Set `overlay_strength: "strong"` for that movie in `movies.json`. The script bumps the dark overlay opacity.

## What This Tool Does NOT Do

- No Instagram or X data (YouTube only)
- No historical benchmarks or trajectory tracking
- No box office prediction
- No automated WordPress publishing
- No scheduling — run manually each week
- No web UI

These are intentional scope limits for v1.

## Tech Stack

- Python 3.10+
- google-api-python-client
- jinja2 (HTML templating)
- pytest (tests)

## License

Internal tool for FilmyCircle. All movie posters used for editorial/critical commentary purposes.
