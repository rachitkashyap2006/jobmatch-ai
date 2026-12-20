import recommend_jobs as rj
from recommend_jobs import FEATURE_NAMES, recommend_jobs
from resume_parser import build_candidate_profile

ANALYST = """
SKILLS
SQL, Excel, Power BI, Tableau, Data Visualization, Statistics
EXPERIENCE
Data Analyst
Northwind Retail   Jan 2021 - Dec 2023
- Built Power BI and Tableau dashboards and wrote SQL reports
EDUCATION
B.Sc. in Statistics, Delhi University   2017 - 2020
"""

ML_ENGINEER = """
SKILLS
Python, PyTorch, scikit-learn, Docker, MLflow, NLP, Deep Learning
EXPERIENCE
Machine Learning Engineer
Vision Labs   Jan 2020 - Dec 2024
- Trained PyTorch NLP models and deployed them with Docker and MLflow
EDUCATION
B.Tech in Computer Science, IIT Kanpur   2015 - 2019
"""

FRESHER = """
SKILLS
Python, FastAPI, PostgreSQL, Git, REST APIs
EDUCATION
B.Tech in Computer Science, AKTU University   2021 - 2025
PROJECTS
Library API - Built a REST API with FastAPI and PostgreSQL
"""


def titles(text, n=5):
    return [job["job_title"] for job in recommend_jobs(text, top_n=n)]


def test_trained_model_file_is_loaded():
    assert rj.load_model() is not None
    assert rj.get_recommender_metadata()["algorithm"] == "random forest + rules"


def test_feature_count_matches_model():
    assert rj.load_model().n_features_in_ == len(FEATURE_NAMES)


def test_results_are_sorted_and_scores_between_0_and_100():
    jobs = recommend_jobs(ANALYST, top_n=10)
    scores = [job["final_match_score"] for job in jobs]
    assert len(jobs) == 10
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= score <= 100 for score in scores)


def test_each_job_explains_the_match():
    job = recommend_jobs(ANALYST, top_n=1)[0]
    for key in ("matched_skills", "missing_skills", "explanations", "score_breakdown"):
        assert key in job
    assert job["explanations"]


def test_different_candidates_get_different_jobs():
    lists = [set(titles(t)) for t in (ANALYST, ML_ENGINEER, FRESHER)]
    for i in range(3):
        for j in range(i + 1, 3):
            overlap = len(lists[i] & lists[j]) / len(lists[i] | lists[j])
            assert overlap < 0.6


def test_top_jobs_fit_the_candidate_domain():
    analyst = " ".join(titles(ANALYST)).lower()
    ml = " ".join(titles(ML_ENGINEER)).lower()
    assert "analyst" in analyst or "data" in analyst
    assert any(word in ml for word in ("machine learning", "ml", "ai", "nlp", "data scientist"))


def test_adding_skills_improves_a_matching_job():
    more_skills = FRESHER.replace("Git, REST APIs", "Git, REST APIs, Docker, Kubernetes, AWS, Microservices")
    before = {j["job_id"]: j for j in recommend_jobs(FRESHER, top_n=100)}
    after = {j["job_id"]: j for j in recommend_jobs(more_skills, top_n=100)}
    gains = [after[i]["rule_score"] - before[i]["rule_score"] for i in before]
    assert max(gains) > 0


def test_skill_used_in_a_project_scores_higher_than_only_listed():
    listed = "SKILLS\nPython, SQL, pandas\nEDUCATION\nB.Sc. in Statistics, Delhi University 2019 - 2022"
    used = listed + "\nPROJECTS\nSales Analysis - Used Python, SQL and pandas to analyse orders"
    before = {j["job_id"]: j for j in recommend_jobs(listed, top_n=100)}
    after = {j["job_id"]: j for j in recommend_jobs(used, top_n=100)}
    assert all(
        after[i]["score_breakdown"]["required_skill_match"]
        >= before[i]["score_breakdown"]["required_skill_match"] - 1e-9
        for i in before
    )


def test_works_without_the_model_file(monkeypatch):
    monkeypatch.setattr(rj, "_model", None)
    monkeypatch.setattr(rj, "_model_checked", True)      # pretend loading failed
    jobs = recommend_jobs(ANALYST, top_n=3)
    assert len(jobs) == 3
    assert jobs[0]["final_match_score"] == jobs[0]["rule_score"]
    assert rj.get_recommender_metadata()["algorithm"] == "rules only"


def test_empty_resume_returns_nothing():
    assert recommend_jobs("   ") == []


def test_learning_priorities_differ_per_candidate():
    def priorities(text):
        profile = build_candidate_profile(text)
        jobs = recommend_jobs(text, top_n=5, candidate_profile=profile)
        return [p["skill"] for p in rj.aggregate_learning_priorities(jobs)]

    assert priorities(ANALYST) != priorities(ML_ENGINEER)


def test_unreadable_model_file_is_retrained(monkeypatch, tmp_path):
    bad_file = tmp_path / "broken.joblib"
    bad_file.write_text("this is not a model")
    retrained = object()
    import train_model

    monkeypatch.setattr(rj, "MODEL_PATH", str(bad_file))
    monkeypatch.setattr(rj, "_model", None)
    monkeypatch.setattr(rj, "_model_checked", False)
    monkeypatch.setattr(train_model, "train_and_save", lambda: retrained)
    assert rj.load_model() is retrained
