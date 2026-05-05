# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

**FilmyCircle Buzz Stats** — a Python CLI tool that fetches YouTube engagement data for Indian movies releasing in the same week and renders HTML cards + a comparison report for copy-paste publishing to a WordPress blog. Also generates JPG images of cards and reports via Playwright.

## Setup

```bash
python -m venv venv
source venv/Scripts/activate   # Windows
pip install -r requirements.txt
playwright install chromium     # for JPG image generation
cp .env.example .env
# Add YOUTUBE_API_KEY to .env
```

## Commands

```bash
# Fresh run (calls YouTube API)
python buzz_stats.py --input sample_input/movies.json

# Regenerate outputs from cached data (no API calls)
python buzz_stats.py --input sample_input/movies.json --cache-only

# Debug: see which videos land in which category
python debug_categories.py runs/<run-folder>/raw/<movie>_youtube_raw.json

# Tests
pytest tests/
pytest tests/test_categorizer.py
```

## Architecture

Data flows linearly through five stages:

1. **Fetch** (`sources/youtube.py`) — runs YouTube searches per movie using `hashtags` + `youtube_queries`, `regionCode="IN"`, 21-day window. Deduplicates by `video_id`, fetches full statistics + duration via `contentDetails`. Filters: title must contain a `filter_keywords` entry; duration must be ≥ 2 minutes. Caches to `runs/<date>/raw/`.

2. **Categorize + Aggregate** (`analyzers/aggregator.py`) — re-applies filter_keywords pre-filter on cached data, then calls `categorize_video()` from `config/categories.py` on each video. Computes headline metrics and per-category breakdowns. Writes to `runs/<date>/stats/`.

3. **Compare** (`analyzers/comparator.py` + `analyzers/tier_calculator.py`) — ranks movies across 4 metrics, computes share-of-voice. Tier assignment: **relative** for multi-movie batches (log10-weighted score normalized; Leading ≥ 80, Strong ≥ 60, Moderate ≥ 40, Building < 40), **absolute** for single-movie runs.

4. **Render** (`output/card_renderer.py`, `output/comparison_renderer.py`) — inline-styled HTML via Jinja2. All styles must be inline — no `<style>` blocks (WordPress compatibility).

5. **Image** (`output/image_renderer.py`) — Playwright headless Chromium renders each HTML card and the comparison report to JPG (2× device scale, quality 92).

### Output structure per run

```
runs/YYYY-MM-DD_<label>/
├── input.json
├── run.log
├── raw/<movie>_youtube_raw.json
├── stats/<movie>_stats.json
├── cards/<movie>.html
├── images/<movie>.jpg              ← JPG of movie card
├── images/comparison_report.jpg   ← JPG of comparison report
├── comparison.json
├── comparison.csv
└── comparison_report.html
```

## Category Rules (priority order, first match wins)

All categories except `official_trailer` require **at least one `filter_keywords` entry in the video title**. Videos with no filter keyword match are excluded entirely from all stats.

| Priority | Category | Match logic |
|---|---|---|
| 1 | `official_trailer` | Video ID matches ID extracted from `official_trailer_url`. Bypasses filter keyword check. |
| 2 | `teaser` | Title has `teaser` AND channel is in `official_channels`. Inactive if `official_channels` is empty. |
| 3 | `director_interview` | Title contains both words from any pair: director+interview, director+speaks, director+reveals, director+talks, director+chat, filmmaker+[same], "with the director", "exclusive with director". |
| 4 | `cast_interview` | Title has any of: `interview`, `exclusive interview`, `actor speaks`, `actress speaks`, `cast interview`, `press conference`. Excluded if title has `director`, `filmmaker`, or `maker`. |
| 5 | `audio_launch` | Title has any of: `audio launch`, `audio function`, `pre release event`, `pre-release event`, `prerelease event`, `trailer launch`, `music launch`. |
| 6 | `reaction` | Title has any of: `reaction`, `reacts to`, `reacting to`. |
| 7 | `review` | Title has `review`. Excluded if title also has `preview` or `reaction`. |
| 8 | `behind_the_scenes` | Title has any of: `making`, `behind the scenes`, `bts`, `making of`, `on set`. |
| 99 | `other` | Everything else that passed the filter keyword check. |

**Note:** `song` category has been removed from scope. Song videos land in `other`.

## Card Display Order

Director + cast interviews are merged into a single **Interviews** row on the card:

```
Official Trailer → Teaser → Interviews → Audio Launch & Events →
Reactions → Reviews → Behind the Scenes → Other
```

## movies.json — Key Fields

```json
{
  "release_week": "2026-04-30",
  "run_label": "april-30-friday",
  "lookback_days": 21,
  "movies": [
    {
      "title": "Kara",
      "release_date": "2026-04-30",
      "language": "Tamil",
      "genre": "Action thriller",
      "poster_url": "...",
      "hashtags": ["#KaraMovie", "#KaraTamil", "#KaraTrailer"],
      "youtube_queries": ["Kara Tamil official trailer", "Kara movie interview", ...],
      "official_channels": [],
      "official_trailer_url": "",
      "overlay_strength": "normal",
      "filter_keywords": ["kara movie", "kara tamil", "#karamovie", "dhanush", "vignesh raja", "mamitha baiju"]
    }
  ]
}
```

**`filter_keywords`** — the most important quality control field. A video must have at least one of these (case-insensitive) in its title to be counted. Keep phrases specific — avoid bare short words that appear in unrelated content (e.g. `"kara"` matches Hindi/Tamil word meaning "do/make"; use `"kara movie"` instead).

**`official_trailer_url`** — fill this in to activate the `official_trailer` category. Leave blank and the trailer lands in `other`.

**`official_channels`** — fill this in to activate the `teaser` category. Leave blank and teasers land in `other`.

## Key Design Constraints

- **Inline HTML only** — no `<style>` blocks, no external CSS; required for WordPress paste.
- **No database** — all persistence is file-based; `--cache-only` re-reads cached raw JSON.
- **Rule-based categorization** — deterministic keyword matching, no ML.
- **Number formatting** — compact form: 1.2M, 380K, 18.5K, 8,234.
- **Quota discipline** — ~100 units per search call, 1 unit per video detail. Stay under 10,000/day.
- **regionCode="IN"** — all YouTube searches scoped to India.
- **Duration filter** — videos under 2 minutes excluded (Shorts). Requires fresh API run; cached data without `duration_seconds` field defaults to pass-through.

## Debugging

Use `debug_categories.py` to inspect how a cached raw file is categorized:

```bash
python debug_categories.py runs/2026-04-30_april-30-friday/raw/kara_youtube_raw.json
```

Prints each category with videos sorted by views. Shows pre-filter exclusion count.
