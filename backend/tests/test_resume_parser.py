from datetime import datetime

from resume_parser import build_candidate_profile

NOW = datetime(2026, 1, 15)

EXPERIENCED = """
SUMMARY
Backend developer.
SKILLS
Python, FastAPI, PostgreSQL, Docker
EXPERIENCE
Backend Developer
Northwind Tech, Pune   Jan 2021 - Dec 2023
- Built REST APIs with FastAPI and PostgreSQL
- Deployed services with Docker
Data Analyst Intern
Beta Labs   Jun 2020 - Aug 2020
- Created reports using SQL
EDUCATION
B.Tech in Computer Science, IIT Delhi   2016 - 2020 | CGPA: 8.4/10
PROJECTS
Library API - Built a REST API using Python and FastAPI
"""


def test_jobs_are_grouped_into_entries():
    profile = build_candidate_profile(EXPERIENCED, now=NOW)
    assert len(profile["work_experience"]) == 1           # not one per bullet
    assert len(profile["internships"]) == 1
    job = profile["work_experience"][0]
    assert job["role"] == "Backend Developer"
    assert job["organization"] == "Northwind Tech"


def test_experience_years_use_months():
    profile = build_candidate_profile(EXPERIENCED, now=NOW)
    assert profile["work_experience_years"] == 3.0
    assert profile["internship_years"] == 0.2              # 3 months
    assert profile["candidate_level"] == "experienced"


def test_education_details():
    education = build_candidate_profile(EXPERIENCED, now=NOW)["education"][0]
    assert education["degree"] == "B.Tech"
    assert education["level"] == "bachelors"
    assert education["institution"] == "IIT Delhi"
    assert education["grade"] == "8.4/10"


def test_skills_know_where_they_were_used():
    profile = build_candidate_profile(EXPERIENCED, now=NOW)
    skills = {item["skill"]: item for item in profile["technical_skills"]}
    assert skills["FastAPI"]["demonstrated"] is True       # used in a job and a project
    assert skills["Python"]["demonstrated"] is True


def test_listed_only_skill_is_not_demonstrated():
    text = "SKILLS\nPython, Kubernetes\nEXPERIENCE\nDeveloper\nAcme 2022 - 2024\n- Wrote Python scripts"
    skills = {i["skill"]: i for i in build_candidate_profile(text, now=NOW)["technical_skills"]}
    assert skills["Python"]["demonstrated"] is True
    assert skills["Kubernetes"]["demonstrated"] is False


def test_fresher_without_experience():
    text = "SKILLS\nPython, SQL\nEDUCATION\nB.Sc. in Statistics, North College (2022-2025)\nPROJECTS\nSales Report - Python and SQL"
    profile = build_candidate_profile(text, now=NOW)
    assert profile["candidate_level"] == "fresher"
    assert profile["experience_years"] is None
    assert any("experience" in w.lower() for w in profile["data_quality_warnings"])


def test_empty_text_gives_warning_not_crash():
    profile = build_candidate_profile("")
    assert profile["candidate_level"] == "unknown"
    assert profile["data_quality_warnings"]
