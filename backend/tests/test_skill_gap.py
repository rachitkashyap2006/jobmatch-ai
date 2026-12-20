from skill_gap import match_required_skills


def test_exact_partial_and_missing():
    matched, partial, missing = match_required_skills(
        ["Power BI", "PostgreSQL"], ["Power BI", "Tableau", "SQL", "NLP"]
    )
    assert matched == ["Power BI"]
    assert {p["required_skill"] for p in partial} == {"Tableau", "SQL"}
    assert missing == ["NLP"]


def test_partial_credit_is_below_one():
    _, partial, _ = match_required_skills(["TensorFlow"], ["PyTorch"])
    assert partial[0]["candidate_skill"] == "TensorFlow"
    assert 0 < partial[0]["transferability"] < 1
