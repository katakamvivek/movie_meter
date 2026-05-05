from typing import Optional

CATEGORY_RULES: list[dict] = [
    {
        "name": "official_trailer",
        "priority": 1,
        "method": "url_match",
        "description": "Matched against movie.official_trailer_url",
    },
    {
        "name": "teaser",
        "priority": 2,
        "method": "keyword",
        "include_keywords": ["teaser"],
        "exclude_keywords": [],
        "requires_official_channel": True,
    },
    {
        "name": "director_interview",
        "priority": 3,
        "method": "all_keywords",
        "include_keyword_groups": [
            ["director", "interview"],
            ["filmmaker", "interview"],
            ["director", "speaks"],
            ["filmmaker", "speaks"],
            ["director", "reveals"],
            ["filmmaker", "reveals"],
            ["director", "talks"],
            ["filmmaker", "talks"],
            ["director", "chat"],
            ["filmmaker", "chat"],
            ["with the director"],
            ["with the filmmaker"],
            ["exclusive with director"],
            ["exclusive with filmmaker"],
        ],
        "exclude_keywords": [],
        "requires_official_channel": False,
    },
    {
        "name": "cast_interview",
        "priority": 4,
        "method": "keyword",
        "include_keywords": [
            "interview", "exclusive interview",
            "actor speaks", "actress speaks", "cast interview",
            "press conference", "chatshow", "chat show", "coverstar",
            "hangout",
        ],
        "exclude_keywords": ["director", "filmmaker", "maker"],
        "requires_official_channel": False,
    },
    {
        "name": "audio_launch",
        "priority": 5,
        "method": "keyword",
        "include_keywords": [
            "audio launch", "audio function",
            "pre release event", "pre-release event", "prerelease event",
            "trailer launch", "music launch", "press meet",
        ],
        "exclude_keywords": [],
        "requires_official_channel": False,
    },
    {
        "name": "reaction",
        "priority": 6,
        "method": "keyword",
        "include_keywords": ["reaction", "reacts to", "reacting to"],
        "exclude_keywords": [],
        "requires_official_channel": False,
    },
    {
        "name": "review",
        "priority": 7,
        "method": "keyword",
        "include_keywords": ["review"],
        "exclude_keywords": ["preview", "reaction"],
        "requires_official_channel": False,
    },
    {
        "name": "behind_the_scenes",
        "priority": 8,
        "method": "keyword",
        "include_keywords": ["making", "behind the scenes", "bts", "making of", "on set"],
        "exclude_keywords": [],
        "requires_official_channel": False,
    },
    {
        "name": "other",
        "priority": 99,
        "method": "fallback",
        "description": "Default catch-all category",
    },
]


def categorize_video(
    video: dict,
    official_channels: list[str],
    trailer_video_id: Optional[str] = None,
    filter_keywords: list[str] | None = None,
) -> str:
    if trailer_video_id and video["id"] == trailer_video_id:
        return "official_trailer"

    title_lower = video["title"].lower()
    channel_lower = video["channel_title"].lower()
    is_official = any(oc.lower() in channel_lower for oc in official_channels)

    # All non-trailer categories require at least one filter keyword in the title
    has_filter_keyword = (
        not filter_keywords
        or any(kw in title_lower for kw in filter_keywords)
    )

    for rule in CATEGORY_RULES:
        if rule["method"] == "url_match":
            continue
        if rule["method"] == "fallback":
            return rule["name"]

        if rule.get("requires_official_channel") and not is_official:
            continue

        if not has_filter_keyword:
            continue

        if rule["method"] == "all_keywords":
            include_match = any(
                all(kw in title_lower for kw in group)
                for group in rule["include_keyword_groups"]
            )
        else:
            include_match = any(kw in title_lower for kw in rule["include_keywords"])

        if not include_match:
            continue

        exclude_match = any(kw in title_lower for kw in rule.get("exclude_keywords", []))
        if exclude_match:
            continue

        return rule["name"]

    return "other"
