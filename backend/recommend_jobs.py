"""Job recommender: rule-based components + a trained Random Forest.

Step 1 - for every job in the catalog five components are computed in [0, 1]:

* required_skill_match  - weighted coverage of the job's required skills (the
  first three count 1.5x). Related skills earn partial credit (skill_gap.py).
  A skill that is only *listed* earns LISTED_ONLY_CREDIT, one *demonstrated* in
  a job, internship, project or certification earns full credit.
* preferred_skill_match - the same for preferred skills.
* semantic_similarity   - TF-IDF cosine similarity of resume and job text,
  min-max scaled over the catalog for this resume.
* role_keyword_match    - overlap of job title/family/domain words with the resume.
* experience_relevance  - fit between the candidate's years and the job's minimum.

Step 2 - the rule score is the weighted sum of these components (RULE_WEIGHTS).

Step 3 - a Random Forest (trained by train_model.py on the labeled resume/job
pairs) predicts how relevant the job is from 18 numbers (FEATURE_NAMES). The
final score is MODEL_SHARE * model + (1 - MODEL_SHARE) * rule score. If the model
file is missing the rule score alone is used.

Scores are ranking signals, not probabilities of being hired.
"""

from __future__ import annotations

import logging
import os
import re

import joblib

from catalog import JOBS, JOB_PREFERRED, JOB_REQUIRED, job_document  # noqa: F401
from resume_parser import build_candidate_profile
from text_similarity import calculate_similarities
from skill_gap import match_required_skills

LOGGER = logging.getLogger(__name__)
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "job_ranker.joblib")
MODEL_SHARE = 0.8          # final = 0.8 * model + 0.2 * rule score
LISTED_ONLY_CREDIT = 0.85

RULE_WEIGHTS = {
    "required_skill_match": 0.40,
    "preferred_skill_match": 0.05,
    "semantic_similarity": 0.20,
    "role_keyword_match": 0.10,
    "experience_relevance": 0.25,
}

_STOP_WORDS = {
    "and", "for", "the", "with", "from", "using", "role", "job", "work",
    "experience", "skills", "skill", "engineer", "analyst", "developer",
    "senior", "junior", "associate", "lead", "intern", "internship",
}


def _profile_skill_credits(profile):
    """Map each profile skill to evidence-based credit (1.0 demonstrated)."""
    credits = {}
    for section in ("technical_skills", "soft_skills"):
        for item in profile.get(section, []):
            credits[item["skill"]] = (
                1.0 if item.get("demonstrated", True) else LISTED_ONLY_CREDIT
            )
    return credits


def _profile_skills(profile):
    return list(_profile_skill_credits(profile))


def _coverage_score(candidate_skills, required_skills, credits=None):
    """Weighted coverage; returns (score, matched, partial, missing)."""
    matched, partial, missing = match_required_skills(candidate_skills, required_skills)
    credits = credits or {}
    weights = {
        skill: (1.5 if index < 3 else 1.0)
        for index, skill in enumerate(required_skills)
    }
    denominator = sum(weights.values())
    exact = sum(weights[skill] * credits.get(skill, 1.0) for skill in matched)
    transfer = sum(
        weights[item["required_skill"]]
        * item["transferability"]
        * credits.get(item["candidate_skill"], 1.0)
        for item in partial
    )
    score = (exact + transfer) / denominator if denominator else 0.0
    return min(score, 1.0), matched, partial, missing


def _experience_fit(profile, job):
    years = profile.get("experience_years")
    try:
        minimum = max(0.0, float(job.get("min_years_experience") or 0))
    except (TypeError, ValueError):
        minimum = 0.0

    level = profile.get("candidate_level", "unknown")
    if level in {"fresher", "intern"} and (years is None or float(years) < 1):
        if minimum == 0:
            return 1.0
        if minimum <= 1:
            return 0.55
        if minimum <= 2:
            return 0.2
        return 0.05
    if years is None:
        return 0.45

    years = max(0.0, float(years))
    if minimum == 0:
        if years >= 5:
            return max(0.35, 1.0 - (years - 4) * 0.08)
        return 1.0
    if years < minimum:
        return max(0.1, 1.0 - (minimum - years) / max(minimum + 1.0, 1.0))
    return max(0.65, 1.0 - max(0.0, years - minimum - 2) * 0.04)


def _tokens(text):
    return {
        token
        for token in re.findall(r"[a-z0-9+#.]+", (text or "").casefold())
        if len(token) > 1 and token not in _STOP_WORDS
    }


def _keyword_score(resume_tokens, job):
    target_terms = _tokens(
        " ".join(str(job.get(f, "")) for f in ("job_title", "job_family", "domain_focus"))
    )
    if not target_terms:
        return 0.0
    return len(resume_tokens & target_terms) / len(target_terms)


def _scale_semantic(scores):
    """Min-max scale this resume's catalog similarities to [0, 1]."""
    if not scores:
        return []
    low, high = min(scores), max(scores)
    if high - low < 1e-9:
        return [0.0 for _ in scores]
    return [(score - low) / (high - low) for score in scores]


def _confidence(profile):
    evidence_groups = (
        bool(profile.get("technical_skills") or profile.get("soft_skills")),
        bool(profile.get("education")),
        bool(profile.get("work_experience") or profile.get("internships")),
        bool(profile.get("projects")),
        bool(profile.get("certifications")),
    )
    count = sum(evidence_groups)
    return "high" if count >= 4 else "moderate" if count >= 2 else "low"


FEATURE_NAMES = [
    "required_skill_match", "preferred_skill_match", "semantic_scaled",
    "role_keyword_match", "experience_fit", "semantic_raw", "exact_fraction",
    "missing_fraction", "partial_fraction", "missing_count",
    "top3_missing_fraction", "job_min_years", "candidate_years", "years_gap",
    "listed_only_fraction", "candidate_level", "project_count",
    "technical_skill_count",
]
_LEVEL_NUMBER = {"fresher": 0, "intern": 0, "junior": 1, "unknown": 1, "experienced": 2}


def build_features(row, profile, credits):
    """The numbers the Random Forest sees for one (resume, job) pair.

    train_model.py and the live recommender both call this function, so the
    model is always given features in the same order and meaning.
    """
    c = row["components"]
    required = row["required"]
    n_required = max(len(required), 1)
    top3 = required[:3]
    listed_only = [s for s in row["matched"] if credits.get(s, 1.0) < 1.0]
    job_years = float(row["job"].get("min_years_experience") or 0)
    years = float(profile.get("experience_years") or 0)
    return [
        c["required_skill_match"],
        c["preferred_skill_match"],
        c["semantic_similarity"],
        c["role_keyword_match"],
        c["experience_relevance"],
        row["semantic_raw"],
        len(row["matched"]) / n_required,
        len(row["missing"]) / n_required,
        len(row["partial"]) / n_required,
        len(row["missing"]),
        sum(1 for s in top3 if s in row["missing"]) / max(len(top3), 1),
        job_years,
        years,
        years - job_years,
        len(listed_only) / max(len(row["matched"]), 1),
        _LEVEL_NUMBER.get(profile.get("candidate_level"), 1),
        len(profile.get("projects", [])),
        len(profile.get("technical_skills", [])),
    ]


_model = None
_model_checked = False


def load_model():
    """Load job_ranker.joblib once.

    If the file is missing or was saved by a different scikit-learn version, a
    new model is trained automatically (a few seconds, once) and saved.
    """
    global _model, _model_checked
    if _model_checked:
        return _model
    _model_checked = True
    try:
        _model = joblib.load(MODEL_PATH)
    except Exception as error:
        LOGGER.warning("Saved model could not be loaded (%s). Training a new one, "
                       "this takes a few seconds...", error)
        try:
            import train_model  # imported here because train_model imports this file

            _model = train_model.train_and_save()
        except Exception:
            LOGGER.exception("Training failed; using rule-based scores only.")
            _model = None
    return _model


def _model_scores(rows):
    """Expected relevance (0 = no, 1 = partial, 2 = high) scaled to 0-100."""
    model = load_model()
    if model is None:
        return None
    probabilities = model.predict_proba([row["features"] for row in rows])
    expected = sum(
        probabilities[:, index] * label for index, label in enumerate(model.classes_)
    )
    return expected / 2 * 100


def _compute_components_for_jobs(resume_text, profile, jobs, required_map, preferred_map, docs):
    """Compute raw per-job components for any normalized list of jobs."""
    credits = _profile_skill_credits(profile)
    candidate_skills = list(credits)
    raw_semantic = calculate_similarities(resume_text, docs)
    scaled_semantic = _scale_semantic(raw_semantic)
    resume_tokens = _tokens(resume_text)

    rows = []
    for job, raw, scaled in zip(jobs, raw_semantic, scaled_semantic):
        required = required_map[job["job_id"]]
        preferred = preferred_map[job["job_id"]]
        req_score, matched, partial, missing = _coverage_score(candidate_skills, required, credits)
        pref_score, pref_matched, pref_partial, pref_missing = _coverage_score(
            candidate_skills, preferred, credits
        )
        row = {
            "job": job,
            "required": required,
            "preferred": preferred,
            "matched": matched,
            "partial": partial,
            "missing": missing,
            "preferred_matched": pref_matched,
            "preferred_partial": pref_partial,
            "preferred_missing": pref_missing,
            "semantic_raw": raw,
            "components": {
                "required_skill_match": req_score,
                "preferred_skill_match": pref_score,
                "semantic_similarity": scaled,
                "role_keyword_match": _keyword_score(resume_tokens, job),
                "experience_relevance": _experience_fit(profile, job),
            },
        }
        row["features"] = build_features(row, profile, credits)
        rows.append(row)
    return rows


def compute_components(resume_text, profile):
    """Compute raw per-job components for the local catalog (independent of the weights)."""
    return _compute_components_for_jobs(
        resume_text,
        profile,
        JOBS,
        JOB_REQUIRED,
        JOB_PREFERRED,
        [job_document(j) for j in JOBS],
    )


def combine(components, weights=None):
    weights = weights or RULE_WEIGHTS
    total = sum(weights.values()) or 1.0
    return sum(components[name] * weight for name, weight in weights.items()) / total * 100


def _explanations(profile, row, experience_score):
    job = row["job"]
    required, preferred = row["required"], row["preferred"]
    credits = _profile_skill_credits(profile)
    reasons = [f"Matched {len(row['matched'])} of {len(required)} required skills exactly."]
    listed_only = [s for s in row["matched"] if credits.get(s, 1.0) < 1.0]
    if listed_only:
        reasons.append(
            "Listed but not demonstrated in a project or job: "
            + ", ".join(listed_only[:4]) + ". Showing them in project work would strengthen the match."
        )
    if row["partial"]:
        reasons.append(
            "Related experience provides partial coverage for "
            + ", ".join(item["required_skill"] for item in row["partial"]) + "."
        )
    if preferred:
        reasons.append(
            f"Matched {len(row['preferred_matched'])} of {len(preferred)} preferred skills."
        )
    if profile.get("projects"):
        n = len(profile["projects"])
        reasons.append(f"Your resume includes {n} project {'example' if n == 1 else 'examples'}.")
    if profile.get("work_experience"):
        reasons.append(
            f"Your resume includes {len(profile['work_experience'])} work experience record(s)."
        )
    if profile.get("internships"):
        reasons.append(f"Your resume includes {len(profile['internships'])} internship record(s).")
    minimum = float(job.get("min_years_experience") or 0)
    if profile.get("candidate_level") in {"fresher", "intern"} and minimum == 0:
        reasons.append("This role is open to entry-level or internship experience.")
    elif experience_score >= 0.75:
        reasons.append("Your stated experience is close to this role's level.")
    else:
        reasons.append("The role asks for more experience than the resume explicitly shows.")
    reasons.append(
        f"Resume-to-role semantic cosine similarity is {row['semantic_raw'] * 100:.1f}%."
    )
    if not row["matched"] and not row["partial"]:
        reasons.append("No required skill match was found in the resume evidence.")
    return reasons


def aggregate_learning_priorities(results, limit=8):
    """Skills that would unlock the most top-ranked roles for this candidate."""
    stats = {}
    for rank, job in enumerate(results):
        weight = job["final_match_score"] / 100 / (1 + 0.15 * rank)
        gaps = [(s, "missing") for s in job["missing_skills"]] + [
            (p["required_skill"], "partial") for p in job["partially_matched_skills"]
        ]
        for skill, status in gaps:
            entry = stats.setdefault(
                skill, {"skill": skill, "jobs": [], "score": 0.0, "statuses": set()}
            )
            entry["jobs"].append(job["job_title"])
            entry["statuses"].add(status)
            entry["score"] += weight * (1.0 if status == "missing" else 0.5)
    ordered = sorted(
        stats.values(), key=lambda e: (-len(e["jobs"]), -e["score"], e["skill"].casefold())
    )
    return [
        {
            "skill": entry["skill"],
            "appears_in_top_jobs": len(entry["jobs"]),
            "job_titles": entry["jobs"],
            "status": "missing" if "missing" in entry["statuses"] else "partially_matched",
            "importance": round(entry["score"], 3),
        }
        for entry in ordered[:limit]
    ]


def recommend_jobs(resume_text, top_n=5, candidate_profile=None, weights=None, use_model=True):
    if not isinstance(resume_text, str) or not resume_text.strip():
        return []

    resume_text = resume_text.strip()
    profile = candidate_profile or build_candidate_profile(resume_text)
    custom_weights = weights is not None
    weights = weights or RULE_WEIGHTS
    confidence = _confidence(profile)
    warnings = list(profile.get("data_quality_warnings", []))
    results = []

    rows = compute_components(resume_text, profile)
    model_scores = _model_scores(rows) if use_model and not custom_weights else None

    for index, row in enumerate(rows):
        job = row["job"]
        components = row["components"]
        rule_score = combine(components, weights)
        if model_scores is None:
            final_score = rule_score
        else:
            final_score = MODEL_SHARE * float(model_scores[index]) + (1 - MODEL_SHARE) * rule_score
        results.append({
            "job_id": str(job["job_id"]),
            "job_title": str(job["job_title"]),
            "job_family": str(job.get("job_family", "")),
            "company_name": str(job.get("company_name", "")),
            "location": str(job.get("location", "")),
            "work_mode": str(job.get("work_mode", "")),
            "employment_type": str(job.get("employment_type", "")),
            "industry": str(job.get("industry", "")),
            "experience_level": str(job["experience_level"]),
            "min_years_experience": int(float(job.get("min_years_experience") or 0)),
            "predicted_relevance": round(final_score, 1),
            "rule_score": round(rule_score, 1),
            "final_match_score": round(final_score, 1),
            "skill_match": round(components["required_skill_match"] * 100, 1),
            "matched_skills": row["matched"],
            "partially_matched_skills": row["partial"],
            "missing_skills": row["missing"],
            "matched_preferred_skills": row["preferred_matched"],
            "partially_matched_preferred_skills": row["preferred_partial"],
            "missing_preferred_skills": row["preferred_missing"],
            "score_breakdown": {
                "required_skill_match": round(components["required_skill_match"] * 100, 1),
                "preferred_skill_match": round(components["preferred_skill_match"] * 100, 1),
                "semantic_similarity": round(row["semantic_raw"] * 100, 1),
                "role_keyword_match": round(components["role_keyword_match"] * 100, 1),
                "experience_relevance": round(components["experience_relevance"] * 100, 1),
            },
            "score_weights": dict(weights),
            "explanations": _explanations(profile, row, components["experience_relevance"]),
            "confidence": confidence,
            "data_quality_warnings": warnings,
        })

    results.sort(key=lambda item: (-item["predicted_relevance"], item["job_title"].casefold()))
    return results[:max(1, min(int(top_n), len(results)))]


def recommend_live_jobs(
    resume_text, live_jobs, top_n=5, candidate_profile=None, weights=None, use_model=True
):
    """Rank live API job postings with the same scoring pipeline and preserve apply URLs."""
    if not isinstance(resume_text, str) or not resume_text.strip() or not live_jobs:
        return []

    resume_text = resume_text.strip()
    profile = candidate_profile or build_candidate_profile(resume_text)
    custom_weights = weights is not None
    weights = weights or RULE_WEIGHTS
    confidence = _confidence(profile)
    warnings = list(profile.get("data_quality_warnings", []))

    required_map = {job["job_id"]: list(job.get("required_skills") or []) for job in live_jobs}
    preferred_map = {job["job_id"]: list(job.get("preferred_skills") or []) for job in live_jobs}
    docs = [
        " ".join(
            [
                str(job.get("job_title", "")),
                str(job.get("job_description", "")),
                " ".join(required_map[job["job_id"]]),
                " ".join(preferred_map[job["job_id"]]),
            ]
        )
        for job in live_jobs
    ]

    rows = _compute_components_for_jobs(
        resume_text, profile, live_jobs, required_map, preferred_map, docs
    )
    model_scores = _model_scores(rows) if use_model and not custom_weights else None

    results = []
    for index, row in enumerate(rows):
        job = row["job"]
        components = row["components"]
        rule_score = combine(components, weights)
        if model_scores is None:
            final_score = rule_score
        else:
            final_score = MODEL_SHARE * float(model_scores[index]) + (1 - MODEL_SHARE) * rule_score
        results.append({
            "job_id": str(job["job_id"]),
            "job_title": str(job["job_title"]),
            "job_family": str(job.get("job_family", "")),
            "company_name": str(job.get("company_name", "")),
            "location": str(job.get("location", "")),
            "work_mode": str(job.get("work_mode", "")),
            "employment_type": str(job.get("employment_type", "")),
            "industry": str(job.get("industry", "")),
            "experience_level": str(job.get("experience_level", "Not specified")),
            "min_years_experience": int(float(job.get("min_years_experience") or 0)),
            "predicted_relevance": round(final_score, 1),
            "rule_score": round(rule_score, 1),
            "final_match_score": round(final_score, 1),
            "skill_match": round(components["required_skill_match"] * 100, 1),
            "matched_skills": row["matched"],
            "partially_matched_skills": row["partial"],
            "missing_skills": row["missing"],
            "matched_preferred_skills": row["preferred_matched"],
            "partially_matched_preferred_skills": row["preferred_partial"],
            "missing_preferred_skills": row["preferred_missing"],
            "score_breakdown": {
                "required_skill_match": round(components["required_skill_match"] * 100, 1),
                "preferred_skill_match": round(components["preferred_skill_match"] * 100, 1),
                "semantic_similarity": round(row["semantic_raw"] * 100, 1),
                "role_keyword_match": round(components["role_keyword_match"] * 100, 1),
                "experience_relevance": round(components["experience_relevance"] * 100, 1),
            },
            "score_weights": dict(weights),
            "explanations": _explanations(profile, row, components["experience_relevance"]),
            "confidence": confidence,
            "data_quality_warnings": warnings,
            "apply_url": job.get("apply_url", ""),
            "source": job.get("source", ""),
            "posted_at": job.get("posted_at", ""),
            "salary": job.get("salary", ""),
            "is_live": True,
        })

    results.sort(key=lambda item: (-item["predicted_relevance"], item["job_title"].casefold()))
    return results[:max(1, min(int(top_n), len(results)))]


def get_recommender_metadata():
    return {
        "algorithm": "random forest + rules" if load_model() is not None else "rules only",
        "score_weights": dict(RULE_WEIGHTS),
        "listed_only_skill_credit": LISTED_ONLY_CREDIT,
        "catalog_size": len(JOBS),
        "note": "Ranking signals from a synthetic job catalog, not hiring probabilities.",
    }
