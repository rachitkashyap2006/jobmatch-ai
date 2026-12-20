from skill_extractor import extract_job_requirements, extract_skills, normalize_skill


def test_finds_basic_skills():
    assert {"Python", "SQL", "Docker"} <= set(extract_skills("I know Python, SQL and Docker."))


def test_hyphen_and_slash_skills_are_found():
    found = extract_skills("scikit-learn, CI/CD, A/B Testing and Agile/Scrum")
    assert {"scikit-learn", "CI/CD", "A/B Testing", "Agile/Scrum"} <= set(found)


def test_aliases_map_to_one_name():
    assert normalize_skill("sklearn") == "scikit-learn"
    assert normalize_skill("k8s") == "Kubernetes"
    assert normalize_skill("Postgres") == "PostgreSQL"


def test_longest_match_wins():
    assert extract_skills("Looker Studio dashboards") == ["Looker Studio"]
    assert "C" not in extract_skills("I use C++ daily")
    assert "JavaScript" not in extract_skills("I use Node.js")


def test_everyday_words_are_not_skills():
    text = "I go to work and strive to excel. React to feedback. Grade C."
    assert extract_skills(text) == []


def test_ambiguous_names_need_context():
    assert "Go" in extract_skills("Languages: Python, Go, C")
    assert "R" in extract_skills("Used R for statistics")
    assert "Excel" in extract_skills("Advanced Excel and Power BI")


def test_job_requirements_split_required_and_preferred():
    result = extract_job_requirements("Need Python and SQL. Nice to have: Tableau.")
    assert result["required_skills"] == ["Python", "SQL"]
    assert result["preferred_skills"] == ["Tableau"]


def test_empty_text_gives_no_skills():
    assert extract_skills("") == []
    assert extract_skills(None) == []
