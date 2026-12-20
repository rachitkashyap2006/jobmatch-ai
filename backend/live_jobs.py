"""Fetch real-world job postings from free public job APIs (no API key needed).

Supported live providers:
* Remotive  (https://remotive.com/api/remote-jobs)       - remote tech & data roles
* Jobicy    (https://jobicy.com/api/v2/remote-jobs)      - global remote roles
* Arbeitnow (https://www.arbeitnow.com/api/job-board-api) - ATS-sourced EU & remote roles

All providers return real company names, descriptions, and direct apply URLs.
Results are cached in memory for CACHE_TTL_SECONDS to stay fast and respectful
of public rate limits.
"""

from __future__ import annotations

import html
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlparse

import requests

from skill_extractor import extract_job_requirements, extract_skills

LOGGER = logging.getLogger(__name__)

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
JOBICY_URL = "https://jobicy.com/api/v2/remote-jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"

REQUEST_TIMEOUT = 10
CACHE_TTL_SECONDS = 600  # 10 minutes
MAX_JOBS_PER_SOURCE = 25
USER_AGENT = "HireLens-ResumeAnalyzer/1.0 (+local-app)"

_cache: dict[tuple[str, str], tuple[float, dict]] = {}

_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_YEARS_RE = re.compile(
    r"\b(\d{1,2})\s*\+?\s*(?:to\s*\d{1,2}\s*)?(?:years?|yrs?)\b.{0,24}\b(?:experience|exp)?\b",
    re.I,
)


class LiveJobsError(RuntimeError):
    """Raised when all live job APIs fail to respond."""


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data):
        if data:
            self._parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "br", "li", "div", "h1", "h2", "h3", "h4"}:
            self._parts.append(" ")

    def get_text(self) -> str:
        return _WHITESPACE_RE.sub(" ", " ".join(self._parts)).strip()


def strip_html(raw: str) -> str:
    """Convert an HTML job description into clean plain text."""
    if not raw:
        return ""
    unescaped = html.unescape(str(raw))
    parser = _TextExtractor()
    try:
        parser.feed(unescaped)
        text = parser.get_text()
    except Exception:
        text = _WHITESPACE_RE.sub(" ", _TAG_STRIP_RE.sub(" ", unescaped)).strip()
    return text


def sanitize_url(raw_url: str) -> str:
    """Allow only valid http/https URLs."""
    candidate = str(raw_url or "").strip()
    if not candidate:
        return ""
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return candidate


def _infer_experience(title: str, level_hint: str, description: str) -> tuple[str, int]:
    """Infer experience label and minimum years from real posting text."""
    combined = f"{title} {level_hint}".lower()
    min_years = 0
    for match in _YEARS_RE.finditer(description[:3000]):
        val = int(match.group(1))
        if 0 < val <= 15:
            min_years = val
            break

    if any(word in combined for word in ("intern", "internship", "trainee", "graduate", "apprentice")):
        return "Entry / Intern", 0
    if any(word in combined for word in ("senior", "staff", "principal", "lead", "director", "head of")):
        return "Senior", max(min_years, 5)
    if any(word in combined for word in ("junior", "jr.", "jr ", "associate", "entry")):
        return "Junior", min(min_years, 2) if min_years else 0
    if level_hint and level_hint.strip() and level_hint.strip().lower() not in {"any", "unknown"}:
        return level_hint.strip(), min_years
    if min_years >= 5:
        return "Senior", min_years
    if min_years >= 2:
        return "Mid-level", min_years
    if min_years == 1:
        return "Junior", 1
    return "Not specified", 0


def _build_live_job(
    *,
    job_id: str,
    title: str,
    company: str,
    location: str,
    work_mode: str,
    employment_type: str,
    industry: str,
    description_html: str,
    apply_url: str,
    source: str,
    posted_at: str = "",
    salary: str = "",
    level_hint: str = "",
    extra_tags: list[str] | None = None,
) -> dict | None:
    clean_url = sanitize_url(apply_url)
    clean_title = str(title or "").strip()
    if not clean_title or not clean_url:
        return None

    description_text = strip_html(description_html)
    reqs = extract_job_requirements(f"{clean_title}\n{description_text}")
    required = list(reqs.get("required_skills") or [])
    preferred = list(reqs.get("preferred_skills") or [])

    if extra_tags:
        tag_skills = extract_skills(" ".join(str(t) for t in extra_tags if t))
        for skill in tag_skills:
            if skill not in required and skill not in preferred:
                required.append(skill)

    # If requirement headers weren't explicit, extract skills from the full description.
    if not required:
        fallback = extract_skills(f"{clean_title} {description_text}")
        required = fallback[:12]

    exp_label, min_years = _infer_experience(clean_title, level_hint, description_text)

    return {
        "job_id": job_id,
        "job_title": clean_title,
        "job_family": industry or clean_title,
        "domain_focus": " ".join(str(t) for t in (extra_tags or [])[:4]),
        "company_name": str(company or "Unknown company").strip(),
        "industry": str(industry or "").strip(),
        "location": str(location or "Remote").strip(),
        "work_mode": str(work_mode or "Remote").strip(),
        "employment_type": str(employment_type or "").strip(),
        "experience_level": exp_label,
        "min_years_experience": min_years,
        "required_skills": required,
        "preferred_skills": preferred,
        "job_description": description_text[:4000],
        "apply_url": clean_url,
        "source": source,
        "posted_at": str(posted_at or "").strip(),
        "salary": str(salary or "").strip(),
        "is_live": True,
    }


def _fetch_remotive(query: str) -> list[dict]:
    params = {"limit": MAX_JOBS_PER_SOURCE}
    if query:
        params["search"] = query
    response = requests.get(
        REMOTIVE_URL,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    jobs = []
    for item in (payload.get("jobs") or [])[:MAX_JOBS_PER_SOURCE]:
        job_type = str(item.get("job_type") or "").replace("_", " ").title()
        built = _build_live_job(
            job_id=f"remotive-{item.get('id')}",
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            location=item.get("candidate_required_location") or "Worldwide",
            work_mode="Remote",
            employment_type=job_type,
            industry=item.get("category", ""),
            description_html=item.get("description", ""),
            apply_url=item.get("url", ""),
            source="Remotive",
            posted_at=str(item.get("publication_date") or "")[:10],
            salary=item.get("salary", ""),
            extra_tags=item.get("tags") or [],
        )
        if built:
            jobs.append(built)
    return jobs


def _fetch_jobicy(query: str) -> list[dict]:
    params = {"count": MAX_JOBS_PER_SOURCE}
    if query:
        # Jobicy's tag parameter works best with a concise single keyword.
        first_term = re.split(r"[,\s]+", query.strip())[0]
        if len(first_term) >= 2:
            params["tag"] = first_term
    response = requests.get(
        JOBICY_URL,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    jobs = []
    for item in (payload.get("jobs") or [])[:MAX_JOBS_PER_SOURCE]:
        industries = item.get("jobIndustry") or []
        job_types = item.get("jobType") or []
        salary = ""
        if item.get("salaryMin") or item.get("salaryMax"):
            currency = item.get("salaryCurrency") or ""
            lo = item.get("salaryMin") or ""
            hi = item.get("salaryMax") or ""
            period = item.get("salaryPeriod") or ""
            salary = f"{currency} {lo}-{hi} {period}".strip(" -")
        built = _build_live_job(
            job_id=f"jobicy-{item.get('id')}",
            title=item.get("jobTitle", ""),
            company=item.get("companyName", ""),
            location=item.get("jobGeo") or "Remote",
            work_mode="Remote",
            employment_type=", ".join(job_types) if isinstance(job_types, list) else str(job_types),
            industry=", ".join(industries) if isinstance(industries, list) else str(industries),
            description_html=item.get("jobDescription") or item.get("jobExcerpt") or "",
            apply_url=item.get("url", ""),
            source="Jobicy",
            posted_at=str(item.get("pubDate") or "")[:10],
            salary=salary,
            level_hint=str(item.get("jobLevel") or ""),
        )
        if built:
            jobs.append(built)
    return jobs


def _fetch_arbeitnow(query: str) -> list[dict]:
    response = requests.get(
        ARBEITNOW_URL,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    items = payload.get("data") or []
    jobs = []
    query_terms = [t for t in re.findall(r"[a-z0-9+#.]+", (query or "").lower()) if len(t) > 1]

    for item in items:
        title = str(item.get("title") or "")
        tags = item.get("tags") or []
        desc = str(item.get("description") or "")
        # Prefer query-matching listings when a search query is provided.
        if query_terms:
            haystack = f"{title} {' '.join(str(t) for t in tags)} {desc[:600]}".lower()
            if not any(term in haystack for term in query_terms):
                continue

        is_remote = bool(item.get("remote"))
        job_types = item.get("job_types") or []
        created_at = item.get("created_at")
        posted = ""
        if isinstance(created_at, (int, float)) and created_at > 0:
            try:
                posted = time.strftime("%Y-%m-%d", time.gmtime(created_at))
            except (OverflowError, OSError, ValueError):
                posted = ""

        built = _build_live_job(
            job_id=f"arbeitnow-{item.get('slug') or len(jobs)}",
            title=title,
            company=item.get("company_name", ""),
            location=item.get("location") or ("Remote" if is_remote else "Europe"),
            work_mode="Remote" if is_remote else "Onsite / Hybrid",
            employment_type=", ".join(str(t) for t in job_types),
            industry=", ".join(str(t) for t in tags[:2]),
            description_html=desc,
            apply_url=item.get("url", ""),
            source="Arbeitnow",
            posted_at=posted,
            extra_tags=tags,
        )
        if built:
            jobs.append(built)
            if len(jobs) >= MAX_JOBS_PER_SOURCE:
                break
    return jobs


def derive_search_query(profile: dict | None, user_query: str = "") -> str:
    """Use the user's explicit search query, or fall back to top resume skills."""
    cleaned = str(user_query or "").strip()
    if cleaned:
        return cleaned[:80]
    if not profile:
        return ""
    tech = profile.get("technical_skills") or []
    # Prefer demonstrated skills first so the search targets the candidate's core stack.
    ordered = sorted(tech, key=lambda item: (not item.get("demonstrated"), item["skill"].lower()))
    top = [item["skill"] for item in ordered[:2] if item.get("skill")]
    return " ".join(top)


def _matches_location(job: dict, location_filter: str) -> bool:
    needle = (location_filter or "").strip().lower()
    if not needle:
        return True
    haystack = f"{job.get('location', '')} {job.get('work_mode', '')}".lower()
    if needle in haystack:
        return True
    if "worldwide" in haystack or "anywhere" in haystack:
        return True
    return False


def fetch_live_jobs(query: str = "", location: str = "") -> dict:
    """Fetch, deduplicate, and optionally filter real-world jobs from all live providers."""
    norm_query = str(query or "").strip().lower()
    norm_location = str(location or "").strip().lower()
    cache_key = (norm_query, norm_location)

    now = time.time()
    cached = _cache.get(cache_key)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    providers = [
        ("Remotive", _fetch_remotive),
        ("Jobicy", _fetch_jobicy),
        ("Arbeitnow", _fetch_arbeitnow),
    ]

    all_jobs: list[dict] = []
    sources_status: dict[str, dict] = {}
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            name: executor.submit(fn, query.strip())
            for name, fn in providers
        }
        for name, future in futures.items():
            try:
                rows = future.result()
                sources_status[name] = {"ok": True, "count": len(rows)}
                all_jobs.extend(rows)
            except requests.RequestException as exc:
                LOGGER.warning("Live job source %s failed: %s", name, exc)
                sources_status[name] = {"ok": False, "count": 0, "error": "Could not reach provider."}
                errors.append(f"{name} could not be reached.")
            except Exception as exc:
                LOGGER.warning("Live job source %s returned invalid data: %s", name, exc)
                sources_status[name] = {"ok": False, "count": 0, "error": "Unexpected response format."}
                errors.append(f"{name} returned an unexpected response.")

    # Deduplicate by apply URL or normalized (company, title)
    seen_urls: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    deduped: list[dict] = []
    for job in all_jobs:
        url_key = job["apply_url"].lower().rstrip("/")
        pair_key = (job["company_name"].lower(), job["job_title"].lower())
        if url_key in seen_urls or pair_key in seen_keys:
            continue
        seen_urls.add(url_key)
        seen_keys.add(pair_key)
        deduped.append(job)

    if not deduped and len(errors) == len(providers):
        raise LiveJobsError(
            "Could not reach any live job boards (Remotive, Jobicy, Arbeitnow). "
            "Check your internet connection or switch to Sample Catalog."
        )

    # Apply optional location filter (keep unfiltered fallback if strict filter empties results)
    filtered = [job for job in deduped if _matches_location(job, norm_location)]
    location_fallback = False
    if norm_location and not filtered and deduped:
        filtered = deduped
        location_fallback = True

    result = {
        "jobs": filtered,
        "total_fetched": len(filtered),
        "sources_checked": [name for name, _ in providers],
        "sources_status": sources_status,
        "warnings": errors + (
            [f"No live roles matched location '{location.strip()}'; showing all matching roles instead."]
            if location_fallback
            else []
        ),
    }
    if filtered:
        _cache[cache_key] = (now, result)
    return result

