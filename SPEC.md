# FilmyCircle Buzz Stats — Implementation Specification

A manual Python tool that fetches YouTube buzz stats for movies releasing the same week and generates publishable HTML reports for FilmyCircle.

## Project Goal

Run before each Friday's movie releases. Takes 1-4 movies as input, fetches YouTube data from the last 21 days, and produces:
- Per-movie HTML cards (stats overlaid on movie poster)
- Comparison report (ranked table + share-of-voice bars)
- CSV and JSON archives

Output is publishable directly on FilmyCircle WordPress.

---

## Tech Stack

- Python 3.10+
- `google-api-python-client` for YouTube Data API v3
- `python-dateutil` for date handling
- `jinja2` for HTML templating
- `playwright` for HTML → JPG image rendering
- Standard library: `json`, `csv`, `argparse`, `pathlib`, `logging`

No database, no scheduler, no web framework. Single CLI script.

---

## Folder Structure

```
filmycircle-buzz-stats/
├── buzz_stats.py                 # Main entry point
├── debug_categories.py           # Debug tool: show category breakdown for a raw cache file
├── sources/
│   ├── __init__.py
│   └── youtube.py                # YouTube API client, search, filter, duration filter
├── analyzers/
│   ├── __init__.py
│   ├── aggregator.py             # Categorize + compute per-movie stats
│   ├── comparator.py             # Cross-movie comparison logic
│   └── tier_calculator.py        # Buzz tier assignment
├── output/
│   ├── __init__.py
│   ├── card_renderer.py          # Per-movie HTML card
│   ├── comparison_renderer.py    # Comparison HTML report
│   ├── image_renderer.py         # HTML → JPG via Playwright
│   ├── csv_writer.py             # CSV output
│   └── json_writer.py            # JSON archive
├── templates/
│   ├── movie_card.html           # Jinja2 template for movie card
│   └── comparison_report.html    # Jinja2 template for weekly roundup
├── config/
│   ├── settings.py               # API keys, constants, weights
│   └── categories.py             # Keyword rules for video categorization
├── sample_input/
│   └── movies.json               # Example input file
├── runs/                         # Generated output, one folder per run
├── requirements.txt
├── .env.example                  # Example env file (rename to .env)
├── .gitignore
└── README.md
```

---

## Input Format

`movies.json` — provided per run via CLI:

```json
{
  "release_week": "2026-05-09",
  "run_label": "may-9-friday",
  "lookback_days": 21,
  "movies": [
    {
      "title": "Kara",
      "release_date": "2026-04-30",
      "language": "Tamil",
      "genre": "Action thriller",
      "poster_url": "https://example.com/kara-banner.jpg",
      "hashtags": ["#Kara", "#KaraMovie", "#KaraTamil"],
      "youtube_queries": [
        "Kara Tamil official trailer",
        "Kara movie song",
        "Kara movie interview",
        "Kara reaction"
      ],
      "official_channels": ["U1 Records", "Sony Music South"],
      "official_trailer_url": "https://www.youtube.com/watch?v=XXXXXX",
      "overlay_strength": "normal",
      "filter_keywords": ["kara movie", "kara tamil", "#karamovie", "dhanush", "vignesh raja"]
    }
  ]
}
```

**Field definitions**:
- `release_week`: ISO date of the Friday release (informational)
- `run_label`: Short slug for output folder naming
- `lookback_days`: Time window for video search (default 21)
- `movies`: List of 1-4 movie objects

**Movie fields**:
- `title`: Display name
- `release_date`: ISO date of release
- `language`: Hindi, Tamil, Telugu, etc.
- `genre`: Free text, displayed on card
- `poster_url`: Direct URL to landscape banner image (manually picked from Google)
- `hashtags`: List of hashtags including the `#` prefix
- `youtube_queries`: List of search queries to run on YouTube
- `official_channels`: List of channel display names considered official (case-insensitive match)
- `official_trailer_url`: Direct URL to the official trailer (always included regardless of date). Activates the `official_trailer` category. Leave blank and the trailer lands in `other`.
- `overlay_strength`: Optional: "normal" (default) or "strong" (for bright images)
- `filter_keywords`: Title must contain at least one of these (case-insensitive) for a video to be counted. Applied at fetch time and again at aggregation time. Use specific phrases (e.g. `"kara movie"`) not bare short words that appear in unrelated content.

---

## Run Command

```bash
python buzz_stats.py --input sample_input/movies.json --output-dir runs/
```

CLI arguments:
- `--input`: Path to `movies.json` (required)
- `--output-dir`: Where to write the run folder (default: `runs/`)
- `--api-key`: YouTube API key (or read from `YOUTUBE_API_KEY` env var)
- `--cache-only`: Skip API calls, regenerate output from cached raw data
- `--verbose`: Detailed logging

---

## Output Structure

Each run creates a timestamped folder under `runs/`:

```
runs/2026-05-09_may-9-friday/
├── input.json                    # Copy of input for archival
├── raw/
│   ├── kara_youtube_raw.json     # Raw API responses, deduplicated
│   ├── pushpa-2_youtube_raw.json
│   └── ...
├── stats/
│   ├── kara_stats.json           # Computed per-movie stats
│   ├── pushpa-2_stats.json
│   └── ...
├── comparison.json               # Cross-movie comparison data
├── comparison.csv                # Spreadsheet view
├── cards/
│   ├── kara.html                 # Per-movie card HTML
│   ├── pushpa-2.html
│   └── ...
├── images/
│   ├── kara.jpg                  # JPG render of movie card
│   ├── pushpa-2.jpg
│   └── comparison_report.jpg     # JPG render of comparison report
└── comparison_report.html        # Weekly roundup HTML
```

---

## Core Logic Flow

### 1. Search and Collect Videos

For each movie:

```
videos = []

# Always include official trailer regardless of date
if movie.official_trailer_url:
    trailer = youtube.get_video_by_url(movie.official_trailer_url)
    videos.append(trailer)

# Run all hashtag and query searches
all_search_terms = movie.hashtags + movie.youtube_queries
published_after = today - timedelta(days=lookback_days)  # default 21 days

for term in all_search_terms:
    results = youtube.search(
        q=term,
        publishedAfter=published_after,
        order="viewCount",
        maxResults=50,
        regionCode="IN",           # India region only
    )
    videos.extend(results)

# Dedup by video_id
videos = dedupe(videos, key="id")

# Fetch full statistics + duration for all unique videos
videos = youtube.fetch_statistics_batch(videos)  # part="snippet,statistics,contentDetails"

# Filter 1: title must contain at least one filter_keyword
videos = [v for v in videos if matches_filter_keywords(v, movie.filter_keywords)]

# Filter 2: drop Shorts and videos under 2 minutes
videos = [v for v in videos if v.duration_seconds >= 120]

# Cache raw response
save_to_cache(movie, videos)
```

### 2. Categorize Videos

Before categorization, the aggregator re-applies the filter_keywords check. Videos with no match are excluded entirely (not counted in any stats, not even `other`).

Keyword-based classification on video title (lowercase), first match wins. All categories except `official_trailer` require at least one `filter_keywords` entry in the title:

| Priority | Category | Match logic |
|---|---|---|
| 1 | `official_trailer` | Video ID matches ID from `official_trailer_url`. Bypasses filter check. |
| 2 | `teaser` | Title has `teaser` AND channel is in `official_channels`. |
| 3 | `director_interview` | Title has both words from any pair: director+interview, director+speaks, director+reveals, director+talks, director+chat, filmmaker+[same], "with the director", "exclusive with director". |
| 4 | `cast_interview` | Title has any of: `interview`, `exclusive interview`, `actor speaks`, `actress speaks`, `cast interview`, `press conference`. Excluded if title has `director`, `filmmaker`, or `maker`. |
| 5 | `audio_launch` | Title has any of: `audio launch`, `audio function`, `pre release event`, `pre-release event`, `prerelease event`, `trailer launch`, `music launch`. |
| 6 | `reaction` | Title has any of: `reaction`, `reacts to`, `reacting to`. |
| 7 | `review` | Title has `review`. Excluded if title has `preview` or `reaction`. |
| 8 | `behind_the_scenes` | Title has any of: `making`, `behind the scenes`, `bts`, `making of`, `on set`. |
| 99 | `other` | Everything else that passed the filter keyword check. |

Note: `song` category is not in scope. Song videos land in `other`.

### 3. Aggregate Per-Movie Stats

Compute for each movie:

```
{
  "movie": "Kara",
  "headline": {
    "total_videos": 94,
    "total_views": 38000000,
    "total_likes": 1200000,
    "total_comments": 68000
  },
  "trailer": {
    "video_id": "...",
    "title": "Kara | Official Trailer",
    "views": 12000000,
    "likes": 380000,
    "comments": 18000,
    "channel": "U1 Records",
    "url": "https://youtube.com/watch?v=...",
    "published_at": "2026-04-15T..."
  },
  "categories": {
    "official_trailer": {"count": 1, "views": 12000000, "likes": 380000},
    "teaser": {"count": 1, "views": 200000, "likes": 8000},
    "director_interview": {"count": 2, "views": 280000, "likes": 8500},
    "cast_interview": {"count": 11, "views": 4200000, "likes": 95000},
    "audio_launch": {"count": 18, "views": 3100000, "likes": 62000},
    "reaction": {"count": 45, "views": 2200000, "likes": 78000},
    "review": {"count": 22, "views": 1100000, "likes": 28000},
    "behind_the_scenes": {"count": 3, "views": 95000, "likes": 4200},
    "other": {"count": 6, "views": 230000, "likes": 11000}
  },
  "metadata": {
    "search_window_start": "2026-04-07",
    "search_window_end": "2026-04-28",
    "videos_in_window": 93,
    "trailer_outside_window": false,
    "unique_channels": 67,
    "official_channel_video_count": 8,
    "fetched_at": "2026-04-28T10:30:00Z"
  }
}
```

### 4. Compute Comparison

For the 4 headline metrics across all movies:

```
{
  "metric_name": "total_views",
  "leader": "Movie A",
  "values": {
    "Movie A": 220000000,
    "Movie B": 42000000,
    "Movie C": 8000000
  },
  "ranks": {
    "Movie A": 1,
    "Movie B": 2,
    "Movie C": 3
  },
  "share_of_voice": {
    "Movie A": 0.815,
    "Movie B": 0.156,
    "Movie C": 0.030
  },
  "leader_ratio_to_second": 5.24
}
```

Generate this for: `total_videos`, `total_views`, `total_likes`, `total_comments`.

### 5. Buzz Tier (Per Movie)

Relative-within-batch scoring. Highest scorer = 100, others scaled proportionally.

```python
def calculate_raw_score(stats):
    score = 0
    if stats['headline']['total_views'] > 0:
        score += math.log10(stats['headline']['total_views']) * 30
    if stats['trailer'] and stats['trailer']['views'] > 0:
        score += math.log10(stats['trailer']['views']) * 20
    score += stats['headline']['total_videos'] * 0.5
    score += stats['categories']['reaction']['count'] * 0.8
    return score

# Normalize within batch
max_score = max(raw_scores)
for movie in movies:
    movie.buzz_score = round((movie.raw_score / max_score) * 100)
    movie.tier = assign_tier(movie.buzz_score)

def assign_tier(score):
    if score >= 80: return "Leading buzz"
    if score >= 60: return "Strong buzz"
    if score >= 40: return "Moderate buzz"
    return "Building buzz"
```

For solo movie weeks (only 1 movie), use absolute thresholds against historical baselines instead of relative scoring.

---

## HTML Card Template

The per-movie card uses this Jinja2 template structure:

```html
<div style="position: relative; width: 100%; min-height: 480px; border-radius: 12px; overflow: hidden;
            background-image: url('{{ movie.poster_url }}'); background-size: cover; background-position: center;
            background-color: #1a1a2e;">

  <div style="position: absolute; inset: 0; background: linear-gradient(180deg,
              rgba(0,0,0,{{ overlay.top }}) 0%,
              rgba(0,0,0,{{ overlay.middle }}) 50%,
              rgba(0,0,0,{{ overlay.bottom }}) 100%);"></div>

  <div style="position: relative; padding: 1.5rem; color: #ffffff;
              font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;">

    <!-- Header: title + tier badge -->
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1.5rem;">
      <div>
        <h2 style="margin: 0 0 6px; color: #ffffff; font-size: 26px; font-weight: 500;">{{ movie.title }}</h2>
        <p style="font-size: 13px; color: rgba(255,255,255,0.85); margin: 0;">
          Releases {{ movie.release_date_display }} · {{ movie.language }} · {{ movie.genre }}
        </p>
      </div>
      <div style="background: rgba(255,255,255,0.95); color: {{ tier.color }};
                  padding: 6px 14px; border-radius: 8px; font-size: 13px; font-weight: 500;">
        {{ tier.label }}
      </div>
    </div>

    <!-- Section label -->
    <p style="font-size: 12px; color: rgba(255,255,255,0.78); margin: 0 0 12px;
              text-transform: uppercase; letter-spacing: 0.5px;">
      YouTube pulse · last {{ lookback_days }} days
    </p>

    <!-- 4 headline metric tiles -->
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
                gap: 10px; margin-bottom: 1.25rem;">
      {% for metric in headline_metrics %}
      <div style="background: rgba(0,0,0,0.6); border: 0.5px solid rgba(255,255,255,0.18);
                  border-radius: 8px; padding: 14px;">
        <p style="font-size: 12px; color: rgba(255,255,255,0.78); margin: 0 0 6px;">{{ metric.label }}</p>
        <p style="font-size: 22px; font-weight: 500; margin: 0; color: #ffffff;">{{ metric.value }}</p>
      </div>
      {% endfor %}
    </div>

    <!-- Breakdown table -->
    <div style="background: rgba(0,0,0,0.6); border: 0.5px solid rgba(255,255,255,0.18);
                border-radius: 8px; padding: 14px 16px; margin-bottom: 1rem;">
      <p style="font-size: 12px; color: rgba(255,255,255,0.78); margin: 0 0 10px;
                text-transform: uppercase; letter-spacing: 0.5px;">Breakdown</p>
      <table style="width: 100%; font-size: 13px; color: #ffffff;">
        {% for row in breakdown_rows %}
        <tr {% if not loop.last %}style="border-bottom: 0.5px solid rgba(255,255,255,0.15);"{% endif %}>
          <td style="padding: 7px 0; color: rgba(255,255,255,0.85);">{{ row.label }}</td>
          <td style="padding: 7px 0; text-align: right; font-weight: 500;">{{ row.value }}</td>
        </tr>
        {% endfor %}
      </table>
    </div>

    <p style="font-size: 11px; color: rgba(255,255,255,0.65); margin: 0;">
      Stats as of {{ run_date_display }} · {{ days_to_release }} days to release ·
      Source: YouTube Data API · Image used for editorial purposes
    </p>
  </div>
</div>
```

**Overlay strength mapping** (for `overlay_strength` config):

| Strength | Top | Middle | Bottom |
|---|---|---|---|
| `light` | 0.20 | 0.40 | 0.75 |
| `normal` (default) | 0.35 | 0.55 | 0.85 |
| `strong` | 0.50 | 0.70 | 0.95 |

**Tier color mapping**:

| Tier | Hex |
|---|---|
| Leading buzz | `#0F6E56` (dark teal) |
| Strong buzz | `#185FA5` (dark blue) |
| Moderate buzz | `#854F0B` (dark amber) |
| Building buzz | `#5F5E5A` (dark gray) |

---

## Comparison Report Template

The comparison HTML contains:

1. Header: "Buzz comparison — [Release Date]"
2. Ranked table (4 metrics: total videos, views, likes, comments)
3. Share-of-voice horizontal bars (4 metrics)
4. Auto-generated narrative paragraph (template-based, see below)
5. Methodology footer

**Narrative generation** (rule-based, no LLM needed):

```python
def generate_narrative(comparison):
    leader = comparison['rankings']['total_views'][0]
    second = comparison['rankings']['total_views'][1]
    leader_views = comparison['metrics']['total_views']['values'][leader]
    second_views = comparison['metrics']['total_views']['values'][second]
    ratio = leader_views / second_views

    leader_share_views = comparison['metrics']['total_views']['share_of_voice'][leader]

    if ratio > 5:
        return f"{leader} dominates buzz this week, commanding {leader_share_views:.0%} of total views with {ratio:.1f}x more views than {second}."
    elif ratio > 2:
        return f"{leader} leads with {leader_share_views:.0%} share, ahead of {second} by a {ratio:.1f}x margin in views."
    else:
        return f"{leader} narrowly edges {second}, holding {leader_share_views:.0%} share with {ratio:.1f}x more views."
```

---

## Number Formatting Rules

Display rules for stats:

| Range | Format | Examples |
|---|---|---|
| ≥ 1,000,000 | "X.XM" | 12,500,000 → "12.5M" |
| 100,000 - 999,999 | "XXXK" | 250,000 → "250K" |
| 10,000 - 99,999 | "XX.XK" | 18,500 → "18.5K" |
| < 10,000 | Plain integer with commas | 8,234 → "8,234" |

Implement as a single `format_compact(n)` utility used everywhere in templates.

---

## YouTube API Quota Management

Per movie:
- 1 search.list call per query/hashtag (~100 units each)
- 1 videos.list call to fetch the trailer (~5 units)
- 1 videos.list batch call for statistics (5 units per 50 videos)

For 4 movies × 7 search terms = ~2,820 units per run. Free quota is 10,000 units/day. Comfortable.

Implement quota tracking:

```python
class QuotaTracker:
    def __init__(self, daily_limit=10000):
        self.daily_limit = daily_limit
        self.used = 0
        self.calls = []

    def consume(self, units, operation):
        self.used += units
        self.calls.append({"op": operation, "units": units, "ts": now()})
        if self.used > self.daily_limit * 0.9:
            log.warning(f"Quota at 90% — {self.used}/{self.daily_limit}")
        if self.used > self.daily_limit:
            raise QuotaExceeded()
```

---

## Error Handling

- API failures: retry up to 3 times with exponential backoff
- Rate limit (429): wait and retry
- Quota exceeded: log clearly, abort gracefully, save partial results
- Invalid trailer URL: log warning, continue without trailer
- No videos found for a movie: generate card with zero stats and clear "No data" indicator
- Broken poster URL: card uses fallback dark gradient

All errors logged to `runs/[run-folder]/run.log`.

---

## Caching Strategy

After fetching, save raw API response to `runs/[folder]/raw/[movie-slug]_youtube_raw.json`.

`--cache-only` flag skips API calls and regenerates output from cached raw data. Useful for:
- Iterating on output format without spending API quota
- Re-running with different categorization rules
- Debugging template issues

---

## Logging

Use Python's `logging` module. Log level configurable via `--verbose`.

Log to both console and `runs/[folder]/run.log`. Include:
- Each API call (operation, quota used, duration)
- Each video found (id, title, channel, category)
- Each dedupe action (which video was duplicate)
- Final stats per movie
- Total runtime and quota consumed

---

## Testing Approach

Include a `tests/` folder with:
- Sample raw YouTube API response fixtures
- Unit tests for categorizer (test each category's keyword rules)
- Unit tests for aggregator (verify counts match fixtures)
- Unit tests for comparator (verify ranks, share_of_voice math)
- Integration test using `--cache-only` against fixtures

Use `pytest`. Aim for >80% coverage on the analyzers and output renderers.

---

## What This Tool Does NOT Do

To prevent scope creep, explicitly:
- No Instagram or X integration (YouTube only)
- No historical benchmarks (single-snapshot only)
- No trajectory tracking across runs
- No box office prediction
- No LLM-generated narrative (template-based only)
- No automated WordPress publishing (manual paste)
- No scheduling, no cron, no daemon
- No web UI or dashboard
- No database (file-based only)

These could be added later but are out of scope for v1.
