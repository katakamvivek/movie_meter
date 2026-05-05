import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")

YOUTUBE_API_DAILY_QUOTA = 10000
YOUTUBE_SEARCH_COST = 100
YOUTUBE_VIDEO_LIST_COST = 1
QUOTA_WARNING_THRESHOLD = 0.9

DEFAULT_LOOKBACK_DAYS = 21
DEFAULT_MAX_RESULTS_PER_QUERY = 50
DEFAULT_OUTPUT_DIR = Path("runs")

RETRY_MAX_ATTEMPTS = 3
RETRY_INITIAL_DELAY_SECONDS = 1.0
RETRY_BACKOFF_MULTIPLIER = 2.0

TIER_THRESHOLDS = {
    "Leading buzz": 80,
    "Strong buzz": 60,
    "Moderate buzz": 40,
    "Building buzz": 0,
}

TIER_COLORS = {
    "Leading buzz": "#0F6E56",
    "Strong buzz": "#185FA5",
    "Moderate buzz": "#854F0B",
    "Building buzz": "#5F5E5A",
}

SOLO_TIER_THRESHOLDS = {
    "Leading buzz": 50_000_000,
    "Strong buzz": 10_000_000,
    "Moderate buzz": 1_000_000,
    "Building buzz": 0,
}

OVERLAY_STRENGTHS = {
    "light":  {"top": 0.20, "middle": 0.40, "bottom": 0.75},
    "normal": {"top": 0.35, "middle": 0.55, "bottom": 0.85},
    "strong": {"top": 0.50, "middle": 0.70, "bottom": 0.95},
}

COMPACT_NUMBER_THRESHOLDS = [
    (1_000_000_000, 1_000_000_000, "B", 1),
    (1_000_000,     1_000_000,     "M", 1),
    (100_000,       1_000,         "K", 0),
    (10_000,        1_000,         "K", 1),
]

SUPPORTED_LANGUAGES = [
    "Hindi", "Tamil", "Telugu", "Malayalam", "Kannada",
    "English", "Bengali", "Marathi", "Punjabi", "Other",
]
