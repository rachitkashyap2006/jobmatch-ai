from fastapi.testclient import TestClient

import main
from tests.conftest import make_pdf

client = TestClient(main.app, raise_server_exceptions=False)
JD = "We need a data analyst with Python, SQL and Power BI. Nice to have: Tableau."


def pdf_file(data, name="resume.pdf", kind="application/pdf"):
    return {"resume": (name, data, kind)}


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_recommend_jobs(resume_pdf):
    response = client.post("/recommend-jobs", files=pdf_file(resume_pdf))
    assert response.status_code == 200
    body = response.json()
    assert len(body["recommended_jobs"]) == 5
    assert body["candidate_profile"]["technical_skills"]
    assert isinstance(body["learning_priorities"], list)


def test_analyze(resume_pdf):
    response = client.post("/analyze", files=pdf_file(resume_pdf), data={"job_description": JD})
    assert response.status_code == 200
    body = response.json()
    assert "Python" in body["matched_skills"]
    assert 0 <= body["final_match_score"] <= 100
    assert body["recommendations"] is not None


def test_short_job_description_is_rejected(resume_pdf):
    response = client.post("/analyze", files=pdf_file(resume_pdf), data={"job_description": "short"})
    assert response.status_code == 400


def test_wrong_file_type_is_rejected():
    response = client.post("/recommend-jobs", files=pdf_file(b"hello", "notes.txt", "text/plain"))
    assert response.status_code == 415


def test_fake_pdf_is_rejected():
    response = client.post("/recommend-jobs", files=pdf_file(b"not really a pdf"))
    assert response.status_code == 422


def test_empty_file_is_rejected():
    assert client.post("/recommend-jobs", files=pdf_file(b"")).status_code == 400


def test_large_file_is_rejected(monkeypatch, resume_pdf):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 100)
    assert client.post("/recommend-jobs", files=pdf_file(resume_pdf)).status_code == 413


def test_scanned_pdf_gets_a_helpful_message():
    response = client.post("/recommend-jobs", files=pdf_file(make_pdf([])))
    assert response.status_code == 422
    assert "scan" in response.json()["detail"].lower()


def test_server_errors_do_not_leak_details(monkeypatch, resume_pdf):
    monkeypatch.setattr(main, "build_candidate_profile", lambda text: 1 / 0)
    response = client.post("/recommend-jobs", files=pdf_file(resume_pdf))
    assert response.status_code == 500
    assert "division" not in response.text


def test_learning_resources_passes_the_language(monkeypatch):
    seen = {}

    def fake_search(skill, language="english", level=None, max_results=5):
        seen[skill] = (language, level)
        return {"videos": [{"title": f"{skill} course", "language": language}], "note": ""}

    monkeypatch.setattr(main, "search_youtube", fake_search)
    response = client.post("/learning-resources", json={
        "skills": ["SQL", "Tableau"], "language": "hindi", "candidate_level": "fresher"})
    assert response.status_code == 200
    assert response.json()["language"] == "hindi"
    assert seen["SQL"] == ("hindi", "beginner")


def test_learning_resources_defaults_to_english(monkeypatch):
    monkeypatch.setattr(main, "search_youtube",
                        lambda skill, language="english", level=None, max_results=5:
                        {"videos": [], "note": language})
    response = client.post("/learning-resources", json={"skills": ["SQL"]})
    assert response.json()["notes"]["SQL"] == "english"


def test_learning_resources_rejects_unknown_language_and_bad_input():
    assert client.post("/learning-resources", json={"skills": ["SQL"], "language": "french"}).status_code == 422
    assert client.post("/learning-resources", json={"skills": []}).status_code == 422
    assert client.post("/learning-resources", json={"skills": ["a"] * 6}).status_code == 422


def test_learning_resources_without_api_key(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    import learning_resources
    monkeypatch.setattr(learning_resources, "load_dotenv", lambda: None)
    response = client.post("/learning-resources", json={"skills": ["SQL"]})
    assert response.status_code == 503
    assert "YOUTUBE_API_KEY" in response.json()["detail"]


def test_all_youtube_failures_return_502(monkeypatch):
    def failing(skill, language="english", level=None, max_results=5):
        raise main.YouTubeError("The daily YouTube API quota is finished.")

    monkeypatch.setattr(main, "search_youtube", failing)
    response = client.post("/learning-resources", json={"skills": ["SQL"]})
    assert response.status_code == 502
    assert "quota" in response.json()["detail"]
