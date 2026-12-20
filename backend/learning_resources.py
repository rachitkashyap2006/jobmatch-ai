"""Find YouTube courses for a skill, in English or Hindi.

How it works
1. Build a search query from the skill, the language and the learner level
   (for example "Power BI full course in Hindi for beginners").
2. Ask the YouTube search API for matching videos (restricted to the chosen
   language with relevanceLanguage).
3. Fetch details of those videos (length, views, likes, language fields).
4. Guess the real language of each video and throw away the wrong ones.
5. Score the rest and return the best few (see score_video).

The API key is read from the YOUTUBE_API_KEY environment variable (backend/.env).
Results are kept in memory, so repeating the same search does not use more of
the free daily YouTube quota.
"""

import math
import os
import re
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from skill_extractor import extract_skills, skill_category

load_dotenv()

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"

LANGUAGES = ("english", "hindi")
_RELEVANCE_LANGUAGE = {"english": "en", "hindi": "hi"}

# Short names are ambiguous on YouTube, so search with a longer phrase.
SEARCH_NAMES = {
    "R": "R programming",
    "C": "C programming",
    "Go": "Golang",
    "Excel": "Microsoft Excel",
    "Git": "Git and GitHub",
    "NLP": "NLP natural language processing",
    "CI/CD": "CI CD pipeline",
    "REST APIs": "REST API",
    "Agile/Scrum": "Agile Scrum",
    "dbt": "dbt data build tool",
    "UAT": "user acceptance testing",
    "JIRA": "Jira",
    "DAX": "DAX Power BI",
    "A/B Testing": "A/B testing",
    "RAG": "RAG retrieval augmented generation",
}

# Words used to understand what a video is about.
_HINDI_WORDS = {
    "hindi", "hinglish", "kaise", "seekhe", "sikhe", "seekho", "sikho", "samjhe",
    "shuru", "poora", "pura", "sabse", "bilkul", "sirf", "wala",
}
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LEARNING_WORDS = re.compile(
    r"full course|complete course|crash course|tutorial|bootcamp|masterclass|"
    r"learn |course", re.I)
_BEGINNER_WORDS = re.compile(
    r"beginner|basics|basic|from scratch|zero to|introduction|intro to|for dummies", re.I)
_PROJECT_WORDS = re.compile(r"project|advanced|real[- ]world|hands[- ]on|in depth", re.I)
_BAD_WORDS = re.compile(
    r"interview questions|#shorts|\bshorts\b|reaction|\breview\b|\bnews\b|"
    r"top \d+|in \d+ minutes?|salary|vs\.? |podcast", re.I)
_STOP_TOKENS = {"course", "tutorial", "programming", "and", "the", "for", "full"}

_cache = {}


class MissingApiKeyError(RuntimeError):
    """YOUTUBE_API_KEY is not set."""


class YouTubeError(RuntimeError):
    """YouTube could not be reached or rejected the request (message is safe to show)."""


# --------------------------------------------------------------------- API
def _api_key():
    return (os.getenv("YOUTUBE_API_KEY") or "").strip()


def _call_youtube(url, params):
    key = _api_key()
    if not key:
        raise MissingApiKeyError("YOUTUBE_API_KEY is not set.")
    try:
        response = requests.get(url, params={**params, "key": key}, timeout=12)
    except requests.RequestException:
        raise YouTubeError("Could not reach YouTube. Check your internet connection.") from None

    if response.status_code != 200:
        try:
            reason = response.json()["error"]["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError, TypeError):
            reason = ""
        if reason in {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
            raise YouTubeError("The daily YouTube API quota is finished. Try again tomorrow.")
        if response.status_code in (400, 403):
            raise YouTubeError(
                "YouTube rejected the request. Check that YOUTUBE_API_KEY is correct "
                "and the YouTube Data API v3 is enabled for it.")
        raise YouTubeError("YouTube returned an error. Please try again later.")
    return response.json()


# --------------------------------------------------------------- helpers
def duration_to_seconds(value):
    """Convert an ISO 8601 duration such as PT1H2M3S to seconds."""
    match = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def format_duration(seconds):
    hours, rest = divmod(int(seconds), 3600)
    minutes = rest // 60
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def detect_language(snippet):
    """Return 'hindi' or 'english' (our best guess from the video details).

    YouTube often leaves the language fields empty, so the title and
    description are used too: Devanagari letters or words such as "Hindi" mean
    a Hindi video.
    """
    title = snippet.get("title", "")
    description = snippet.get("description", "")[:300]
    audio = (snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage") or "").lower()

    if audio.startswith("hi") or _DEVANAGARI.search(title):
        return "hindi"
    title_words = set(re.findall(r"[a-z]+", title.lower()))
    has_hindi_word = bool(title_words & _HINDI_WORDS)
    mostly_hindi_description = len(_DEVANAGARI.findall(description)) > 15
    if has_hindi_word or mostly_hindi_description:
        return "hindi"
    return "english"


def _topic_words(search_name):
    words = re.findall(r"[a-z0-9+#.]+", search_name.lower())
    return [w for w in words if w not in _STOP_TOKENS] or words


def build_queries(skill, language, level, soft_skill=False):
    """Main search text first, then an alternative to use if too few videos are found."""
    name = SEARCH_NAMES.get(skill, skill)
    if soft_skill:
        base = f"{name} skills course"
        if language == "hindi":
            return [f"{base} in Hindi", f"{name} kaise seekhe Hindi"]
        return [base, f"{name} skills training"]

    suffix = " for beginners" if level == "beginner" else " with projects" if level == "intermediate" else ""
    if language == "hindi":
        return [f"{name} full course in Hindi{suffix}", f"{name} tutorial Hindi"]
    return [f"{name} full course{suffix}", f"{name} complete tutorial"]


# --------------------------------------------------------------- scoring
# Weights add up to 1.0. The scores are only used to put videos in order.
# (Language is not scored: videos in the wrong language are removed earlier.)
SCORE_WEIGHTS = {
    "topic": 0.35,       # the skill name is in the title (earlier is better)
    "duration": 0.20,    # long enough to be a course, not absurdly long
    "popularity": 0.15,  # views (log scale)
    "intent": 0.10,      # looks like a course/tutorial (and matches the level)
    "likes": 0.10,       # like / view ratio
    "recent": 0.10,      # newer videos first (tools change quickly)
}


def score_video(video, skill, topic_words, level, soft_skill):
    """Return a score between 0 and 1, or None if the video should be skipped."""
    snippet = video["snippet"]
    title = snippet.get("title", "")
    title_lower = title.lower()

    # The skill must be in the TITLE. Descriptions are often stuffed with
    # keywords, so they are not trusted. Aliases such as "ML" also count.
    in_title = all(word in title_lower for word in topic_words) or skill in extract_skills(title)
    if not in_title:
        return None
    topic = 1.0 if title_lower.find(topic_words[0]) < 40 else 0.7

    seconds = duration_to_seconds(video["contentDetails"].get("duration"))
    minimum = 600 if soft_skill else 1200   # shorter than 10/20 minutes is not a course
    if seconds < minimum:
        return None
    hours = seconds / 3600
    duration = min(1.0, hours / 2) if hours <= 10 else max(0.5, 1 - (hours - 10) / 20)

    stats = video.get("statistics", {})
    views = int(stats.get("viewCount", 0) or 0)
    popularity = min(1.0, math.log10(views + 1) / 6.5)
    if "likeCount" in stats and views > 0:
        likes = min(1.0, int(stats["likeCount"]) / views / 0.04)
    else:
        likes = 0.5                        # likes hidden: neutral

    intent = 0.3
    if _LEARNING_WORDS.search(title):
        intent = 0.7
    if level == "beginner" and _BEGINNER_WORDS.search(title):
        intent = 1.0
    elif level == "intermediate" and _PROJECT_WORDS.search(title):
        intent = 1.0
    elif level is None and _LEARNING_WORDS.search(title):
        intent = 0.8

    try:
        published = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
        age_years = (datetime.now(timezone.utc) - published).days / 365
    except (KeyError, ValueError):
        age_years = 5
    recent = 1.0 if age_years <= 2 else max(0.3, 1 - 0.12 * (age_years - 2))

    parts = {
        "topic": topic, "duration": duration,
        "popularity": popularity, "intent": intent, "likes": likes, "recent": recent,
    }
    score = sum(SCORE_WEIGHTS[name] * value for name, value in parts.items())
    if _BAD_WORDS.search(title):
        score -= 0.25
    return score


# ----------------------------------------------------------------- search
def _fetch_candidates(query, language, soft_skill):
    """Search YouTube, then load the details of the videos that were found."""
    params = {
        "part": "snippet", "type": "video", "q": query, "maxResults": 25,
        "order": "relevance", "safeSearch": "moderate",
        "relevanceLanguage": _RELEVANCE_LANGUAGE[language],
        "videoDuration": "medium" if soft_skill else "long",
    }
    if language == "hindi":
        params["regionCode"] = "IN"
    found = _call_youtube(SEARCH_URL, params).get("items", [])
    ids = [item["id"]["videoId"] for item in found if item.get("id", {}).get("videoId")]
    if not ids:
        return []
    details = _call_youtube(VIDEOS_URL, {
        "part": "snippet,contentDetails,statistics,status", "id": ",".join(ids)})
    return [v for v in details.get("items", [])
            if v.get("status", {}).get("privacyStatus") == "public"]


def _rank(videos, language, skill, topic_words, level, soft_skill):
    ranked = []
    for video in videos:
        if detect_language(video["snippet"]) != language:
            continue
        score = score_video(video, skill, topic_words, level, soft_skill)
        if score is not None:
            ranked.append((score, video))
    ranked.sort(key=lambda item: -item[0])
    return ranked


def _to_result(video, language):
    snippet = video["snippet"]
    thumbs = snippet.get("thumbnails", {})
    thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
    seconds = duration_to_seconds(video["contentDetails"].get("duration"))
    return {
        "video_id": video["id"],
        "title": snippet.get("title", ""),
        "channel": snippet.get("channelTitle", ""),
        "url": f"https://www.youtube.com/watch?v={video['id']}",
        "thumbnail": thumb,
        "duration": format_duration(seconds),
        "views": int(video.get("statistics", {}).get("viewCount", 0) or 0),
        "published": snippet.get("publishedAt", "")[:10],
        "language": language,
    }


def _best_videos(skill, language, level, max_results):
    soft_skill = skill_category(skill) == "soft"
    topic_words = _topic_words(SEARCH_NAMES.get(skill, skill))
    ranked, seen = [], set()
    for query in build_queries(skill, language, level, soft_skill):
        candidates = [v for v in _fetch_candidates(query, language, soft_skill)
                      if v["id"] not in seen]
        seen.update(v["id"] for v in candidates)
        ranked = sorted(ranked + _rank(candidates, language, skill, topic_words, level, soft_skill),
                        key=lambda item: -item[0])
        if len(ranked) >= max_results:      # enough good videos, save API quota
            break

    chosen, per_channel = [], {}
    for _, video in ranked:                 # at most 2 videos from one channel
        channel = video["snippet"].get("channelId", "")
        if per_channel.get(channel, 0) >= 2:
            continue
        per_channel[channel] = per_channel.get(channel, 0) + 1
        chosen.append(_to_result(video, language))
        if len(chosen) == max_results:
            break
    return chosen


def search_youtube(skill, language="english", level=None, max_results=5):
    """Return {"videos": [...], "note": text} for one skill.

    language is "english" or "hindi". level is "beginner", "intermediate" or None.
    """
    language = language if language in LANGUAGES else "english"
    key = (skill.strip().lower(), language, level, max_results)
    if key in _cache:
        return _cache[key]

    videos = _best_videos(skill, language, level, max_results)
    note = ""
    if language == "hindi" and len(videos) < 2:
        english = _best_videos(skill, "english", level, max_results - len(videos))
        if english:
            note = (f"Only {len(videos)} Hindi video(s) found for {skill}, "
                    "so English videos are added below.")
            videos += english
        elif not videos:
            note = f"No suitable Hindi videos were found for {skill}."
    elif not videos:
        note = f"No suitable videos were found for {skill}."

    _cache[key] = {"videos": videos, "note": note}
    return _cache[key]


def clear_cache():
    _cache.clear()
