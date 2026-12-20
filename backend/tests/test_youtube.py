"""YouTube logic tested with fake responses (no internet, no real key)."""

import pytest

import learning_resources as lr

HINDI_TITLE = "Python Full Course in Hindi | पायथन सीखें"
ENGLISH_TITLE = "Python Full Course for Beginners"


def video(video_id, title, minutes=180, views=500_000, likes=20_000, audio=None, year="2025"):
    return {
        "id": video_id,
        "snippet": {
            "title": title, "description": "Learn Python step by step",
            "channelTitle": f"Channel {video_id}", "channelId": f"chan-{video_id}",
            "publishedAt": f"{year}-03-01T00:00:00Z",
            "thumbnails": {"high": {"url": "https://img/x.jpg"}},
            **({"defaultAudioLanguage": audio} if audio else {}),
        },
        "contentDetails": {"duration": f"PT{minutes // 60}H{minutes % 60}M"},
        "statistics": {"viewCount": str(views), "likeCount": str(likes)},
        "status": {"privacyStatus": "public"},
    }


@pytest.fixture
def fake_youtube(monkeypatch):
    """Pretend YouTube returns this list of videos for every search."""
    state = {"videos": [], "calls": []}

    def fake_call(url, params):
        state["calls"].append((url, params))
        if url == lr.SEARCH_URL:
            return {"items": [{"id": {"videoId": v["id"]}} for v in state["videos"]]}
        return {"items": state["videos"]}

    monkeypatch.setattr(lr, "_call_youtube", fake_call)
    lr.clear_cache()
    yield state
    lr.clear_cache()


def test_detects_hindi_and_english():
    assert lr.detect_language({"title": HINDI_TITLE}) == "hindi"
    assert lr.detect_language({"title": "Python tutorial", "defaultAudioLanguage": "hi"}) == "hindi"
    assert lr.detect_language({"title": "Python kaise seekhe"}) == "hindi"
    assert lr.detect_language({"title": ENGLISH_TITLE}) == "english"


def test_queries_follow_language_and_level():
    assert "Hindi" in lr.build_queries("SQL", "hindi", None)[0]
    assert "Hindi" not in lr.build_queries("SQL", "english", None)[0]
    assert "beginners" in lr.build_queries("SQL", "english", "beginner")[0]
    assert lr.build_queries("R", "english", None)[0].startswith("R programming")


def test_duration_helpers():
    assert lr.duration_to_seconds("PT1H2M3S") == 3723
    assert lr.duration_to_seconds("nonsense") == 0
    assert lr.format_duration(3723) == "1h 2m"


def test_hindi_preference_returns_only_hindi_videos(fake_youtube):
    fake_youtube["videos"] = [
        video("h1", HINDI_TITLE), video("h2", "Python Tutorial Hindi complete course"),
        video("e1", ENGLISH_TITLE),
    ]
    result = lr.search_youtube("Python", language="hindi")
    assert {v["video_id"] for v in result["videos"]} == {"h1", "h2"}
    assert all(v["language"] == "hindi" for v in result["videos"])
    assert result["note"] == ""


def test_english_preference_removes_hindi_videos(fake_youtube):
    fake_youtube["videos"] = [video("h1", HINDI_TITLE), video("e1", ENGLISH_TITLE)]
    result = lr.search_youtube("Python", language="english")
    assert [v["video_id"] for v in result["videos"]] == ["e1"]


def test_hindi_falls_back_to_english_with_a_note(fake_youtube):
    fake_youtube["videos"] = [video("e1", ENGLISH_TITLE), video("e2", "Python Complete Course")]
    result = lr.search_youtube("Python", language="hindi")
    assert result["videos"] and all(v["language"] == "english" for v in result["videos"])
    assert "Hindi" in result["note"]


def test_search_is_limited_to_the_chosen_language(fake_youtube):
    fake_youtube["videos"] = [video("h1", HINDI_TITLE)]
    lr.search_youtube("Python", language="hindi")
    search_params = fake_youtube["calls"][0][1]
    assert search_params["relevanceLanguage"] == "hi"


def test_bad_videos_are_skipped(fake_youtube):
    fake_youtube["videos"] = [
        video("ok", ENGLISH_TITLE),
        video("short", "Python in 5 minutes", minutes=5),
        video("offtopic", "Cooking pasta full course"),
    ]
    ids = [v["video_id"] for v in lr.search_youtube("Python")["videos"]]
    assert ids == ["ok"]


def test_better_video_ranks_first(fake_youtube):
    fake_youtube["videos"] = [
        video("weak", "Python class notes", views=800, likes=5, year="2015"),
        video("strong", "Python Full Course for Beginners", views=3_000_000, likes=120_000),
    ]
    ids = [v["video_id"] for v in lr.search_youtube("Python", level="beginner")["videos"]]
    assert ids[0] == "strong"


def test_at_most_two_videos_per_channel(fake_youtube):
    videos = [video(f"v{i}", f"Python Full Course part {i}") for i in range(4)]
    for v in videos:
        v["snippet"]["channelId"] = "same-channel"
    fake_youtube["videos"] = videos
    assert len(lr.search_youtube("Python")["videos"]) == 2


def test_results_are_cached(fake_youtube):
    fake_youtube["videos"] = [video("e1", ENGLISH_TITLE)]
    lr.search_youtube("Python", language="english")
    calls = len(fake_youtube["calls"])
    lr.search_youtube("python", language="english")
    assert len(fake_youtube["calls"]) == calls
    lr.search_youtube("Python", language="hindi")        # different language: new search
    assert len(fake_youtube["calls"]) > calls


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.setattr(lr, "load_dotenv", lambda: None)
    with pytest.raises(lr.MissingApiKeyError):
        lr._call_youtube(lr.SEARCH_URL, {})


def test_errors_never_contain_the_api_key(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "SECRET-KEY-123")

    def broken_get(url, params=None, timeout=None):
        raise lr.requests.ConnectionError(f"failed: {url}?key={params['key']}")

    monkeypatch.setattr(lr.requests, "get", broken_get)
    with pytest.raises(lr.YouTubeError) as error:
        lr._call_youtube(lr.SEARCH_URL, {})
    assert "SECRET" not in str(error.value)
