from analyzers.comparator import compare_movies

STATS_A = {
    "movie": "Alpha",
    "headline": {"total_views": 10_000_000, "total_videos": 80, "total_likes": 300_000, "total_comments": 15_000},
    "categories": {},
    "trailer": None,
    "metadata": {},
}
STATS_B = {
    "movie": "Beta",
    "headline": {"total_views": 2_000_000, "total_videos": 40, "total_likes": 60_000, "total_comments": 5_000},
    "categories": {},
    "trailer": None,
    "metadata": {},
}
STATS_C = {
    "movie": "Gamma",
    "headline": {"total_views": 500_000, "total_videos": 20, "total_likes": 10_000, "total_comments": 1_000},
    "categories": {},
    "trailer": None,
    "metadata": {},
}


def test_leader_is_top_views():
    result = compare_movies([STATS_A, STATS_B, STATS_C])
    assert result["metrics"]["total_views"]["leader"] == "Alpha"


def test_rankings_order():
    result = compare_movies([STATS_A, STATS_B, STATS_C])
    assert result["rankings"]["total_views"] == ["Alpha", "Beta", "Gamma"]


def test_share_of_voice_sums_to_one():
    result = compare_movies([STATS_A, STATS_B, STATS_C])
    total_sov = sum(result["metrics"]["total_views"]["share_of_voice"].values())
    assert abs(total_sov - 1.0) < 0.01


def test_ranks_assigned_correctly():
    result = compare_movies([STATS_A, STATS_B, STATS_C])
    ranks = result["metrics"]["total_views"]["ranks"]
    assert ranks["Alpha"] == 1
    assert ranks["Beta"] == 2
    assert ranks["Gamma"] == 3


def test_leader_ratio():
    result = compare_movies([STATS_A, STATS_B, STATS_C])
    ratio = result["metrics"]["total_views"]["leader_ratio_to_second"]
    assert abs(ratio - 5.0) < 0.1


def test_two_movies():
    result = compare_movies([STATS_A, STATS_B])
    assert result["metrics"]["total_views"]["leader"] == "Alpha"
    assert len(result["rankings"]["total_views"]) == 2


def test_all_metrics_present():
    result = compare_movies([STATS_A, STATS_B])
    for metric in ["total_views", "total_videos", "total_likes", "total_comments"]:
        assert metric in result["metrics"]
