from unittest.mock import MagicMock, patch

import pytest
import requests
from fastapi.testclient import TestClient

import live_jobs
import main

client = TestClient(main.app, raise_server_exceptions=False)


def _mock_response(payload, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    resp.raise_for_status.return_value = None
    return resp


def _fake_get(url, **kwargs):
    if "remotive.com" in url:
        return _mock_response({
            "jobs": [
                {
                    "id": 101,
                    "title": "Junior Data Analyst",
                    "company_name": "Acme Analytics",
                    "candidate_required_location": "Worldwide",
                    "job_type": "full_time",
                    "category": "Data",
                    "publication_date": "2026-12-10T10:00:00",
                    "salary": "$60,000 - $80,000",
                    "url": "https://remotive.com/remote-jobs/data/junior-data-analyst-101",
                    "description": "<p>Requirements: Python, SQL, pandas. Nice to have: Power BI.</p>",
                    "tags": ["python", "sql"],
                },
                {
                    # Unsafe URL should be skipped
                    "id": 102,
                    "title": "Bad Link Role",
                    "company_name": "Spam Corp",
                    "url": "javascript:alert(1)",
                    "description": "<p>Python</p>",
                },
            ]
        })
    if "jobicy.com" in url:
        return _mock_response({
            "jobs": [
                {
                    "id": 202,
                    "jobTitle": "Python Backend Developer",
                    "companyName": "CloudForge",
                    "jobGeo": "USA",
                    "jobIndustry": ["Engineering"],
                    "jobType": ["Full-Time"],
                    "jobLevel": "Mid",
                    "pubDate": "2026-12-12T08:00:00+00:00",
                    "salaryCurrency": "USD",
                    "salaryMin": 90000,
                    "salaryMax": 120000,
                    "salaryPeriod": "yearly",
                    "url": "https://jobicy.com/jobs/202-python-backend",
                    "jobDescription": "<div><p>We need Python, FastAPI, Docker and PostgreSQL. 3+ years experience.</p></div>",
                }
            ]
        })
    if "arbeitnow.com" in url:
        return _mock_response({
            "data": [
                {
                    "slug": "data-engineer-berlin-303",
                    "title": "Data Engineer (m/f/d)",
                    "company_name": "EuroData GmbH",
                    "location": "Berlin, Germany",
                    "remote": True,
                    "job_types": ["full-time"],
                    "tags": ["Python", "SQL"],
                    "created_at": 1765000000,
                    "url": "https://www.arbeitnow.com/jobs/data-engineer-berlin-303",
                    "description": "<p>Required: Python, SQL, Docker, Airflow.</p>",
                },
                {
                    # Duplicate of Remotive role should be deduplicated
                    "slug": "dup-acme",
                    "title": "Junior Data Analyst",
                    "company_name": "Acme Analytics",
                    "location": "Remote",
                    "remote": True,
                    "tags": ["Python"],
                    "url": "https://www.arbeitnow.com/jobs/dup-acme",
                    "description": "<p>Python SQL</p>",
                },
            ]
        })
    raise AssertionError(f"Unexpected URL: {url}")


@pytest.fixture(autouse=True)
def clear_live_cache():
    live_jobs._cache.clear()
    yield
    live_jobs._cache.clear()


def test_strip_html_and_sanitize_url():
    assert live_jobs.strip_html("<p>Python &amp; <strong>SQL</strong></p>") == "Python & SQL"
    assert live_jobs.sanitize_url("https://example.com/job/1") == "https://example.com/job/1"
    assert live_jobs.sanitize_url("javascript:alert(1)") == ""
    assert live_jobs.sanitize_url("") == ""


def test_derive_search_query_prefers_demonstrated_skills():
    profile = {
        "technical_skills": [
            {"skill": "Excel", "demonstrated": False},
            {"skill": "Python", "demonstrated": True},
            {"skill": "SQL", "demonstrated": True},
        ]
    }
    assert live_jobs.derive_search_query(profile, "") == "Python SQL"
    assert live_jobs.derive_search_query(profile, "react developer") == "react developer"


def test_fetch_live_jobs_merges_and_deduplicates():
    with patch("live_jobs.requests.get", side_effect=_fake_get):
        data = live_jobs.fetch_live_jobs(query="Python")

    assert data["total_fetched"] == 3
    sources = {job["source"] for job in data["jobs"]}
    assert sources == {"Remotive", "Jobicy", "Arbeitnow"}
    assert all(job["apply_url"].startswith("https://") for job in data["jobs"])
    assert data["sources_status"]["Remotive"]["ok"] is True


def test_fetch_live_jobs_survives_partial_outage():
    def partial_get(url, **kwargs):
        if "jobicy.com" in url:
            raise requests.Timeout("timeout")
        return _fake_get(url, **kwargs)

    with patch("live_jobs.requests.get", side_effect=partial_get):
        data = live_jobs.fetch_live_jobs(query="Python")

    assert data["total_fetched"] == 2
    assert data["sources_status"]["Jobicy"]["ok"] is False
    assert any("Jobicy" in w for w in data["warnings"])


def test_fetch_live_jobs_raises_when_all_sources_fail():
    with patch("live_jobs.requests.get", side_effect=requests.ConnectionError("offline")):
        with pytest.raises(live_jobs.LiveJobsError):
            live_jobs.fetch_live_jobs(query="Python")


def test_recommend_live_jobs_endpoint(resume_pdf):
    with patch("live_jobs.requests.get", side_effect=_fake_get):
        response = client.post(
            "/recommend-live-jobs",
            files={"resume": ("resume.pdf", resume_pdf, "application/pdf")},
            data={"query": "Python", "location": ""},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["source_mode"] == "live"
    assert body["jobs_fetched"] == 3
    assert len(body["recommended_jobs"]) == 3
    for job in body["recommended_jobs"]:
        assert job["is_live"] is True
        assert job["apply_url"].startswith("https://")
        assert job["source"] in {"Remotive", "Jobicy", "Arbeitnow"}


def test_recommend_live_jobs_endpoint_returns_502_when_offline(resume_pdf):
    with patch("live_jobs.requests.get", side_effect=requests.ConnectionError("offline")):
        response = client.post(
            "/recommend-live-jobs",
            files={"resume": ("resume.pdf", resume_pdf, "application/pdf")},
        )
    assert response.status_code == 502

