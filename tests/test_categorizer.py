import pytest
from config.categories import categorize_video


OFFICIAL_CHANNELS = ["U1 Records"]
TRAILER_ID = "trailer001"


def make_video(vid_id: str, title: str, channel: str = "SomeChannel") -> dict:
    return {"id": vid_id, "title": title, "channel_title": channel}


def test_official_trailer_by_id():
    v = make_video("trailer001", "Kara | Official Trailer", "U1 Records")
    assert categorize_video(v, OFFICIAL_CHANNELS, TRAILER_ID) == "official_trailer"


def test_teaser_official_channel():
    v = make_video("t1", "Kara Teaser", "U1 Records")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "teaser"


def test_teaser_unofficial_channel_falls_through():
    v = make_video("t2", "Kara Teaser", "RandomFan")
    result = categorize_video(v, OFFICIAL_CHANNELS)
    assert result != "teaser"


def test_song_lyrical():
    v = make_video("s1", "Kara - Theme Song | Lyrical Video")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "song"


def test_song_audio():
    v = make_video("s2", "Kara Audio Song | Full")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "song"


def test_song_reaction_excluded():
    v = make_video("s3", "Kara Song Reaction | My Thoughts")
    result = categorize_video(v, OFFICIAL_CHANNELS)
    assert result == "reaction"


def test_director_interview():
    v = make_video("d1", "Kara - Director Interview | Filmmaker Speaks")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "director_interview"


def test_cast_interview():
    v = make_video("i1", "Kara - Cast Interview | Exclusive")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "cast_interview"


def test_cast_interview_excludes_director():
    # "director" in title → excluded from cast_interview; no director_interview phrase match → falls to "other"
    v = make_video("i2", "Kara - Director Exclusive Interview")
    result = categorize_video(v, OFFICIAL_CHANNELS)
    assert result != "cast_interview"


def test_reaction():
    v = make_video("r1", "Kara Trailer Reaction | Mind Blown!")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "reaction"


def test_review():
    v = make_video("rv1", "Kara Movie Review | Worth Watching?")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "review"


def test_review_excludes_preview():
    v = make_video("rv2", "Kara Movie Preview & First Look")
    result = categorize_video(v, OFFICIAL_CHANNELS)
    assert result != "review"


def test_behind_the_scenes():
    v = make_video("b1", "Kara - Behind the Scenes | Action Sequences")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "behind_the_scenes"


def test_bts_shorthand():
    v = make_video("b2", "Kara BTS Footage")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "behind_the_scenes"


def test_other_fallback():
    v = make_video("o1", "Kara Fan Edit | Best Moments")
    assert categorize_video(v, OFFICIAL_CHANNELS) == "other"
