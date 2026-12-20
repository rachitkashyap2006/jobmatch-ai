"""Job catalog loading, validated once at import and shared by all modules."""

from __future__ import annotations

import csv
from pathlib import Path

from skill_extractor import normalize_skill

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "claude_dataset"
JOBS_PATH = DATA_DIR / "jobs.csv"

REQUIRED_COLUMNS = {
    "job_id", "job_title", "job_description", "required_skills",
    "preferred_skills", "experience_level", "min_years_experience",
}


def split_skills(value) -> list[str]:
    """Split a ``;``-separated skill cell into de-duplicated canonical names."""
    skills = (
        normalize_skill(item.strip())
        for item in str(value or "").split(";")
        if item.strip()
    )
    return list(dict.fromkeys(skills))


def load_jobs(path: Path = JOBS_PATH) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Job catalog not found: {path}")
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError(f"No jobs were found in {path}")
    missing = REQUIRED_COLUMNS.difference(rows[0])
    if missing:
        raise ValueError(f"Missing columns in jobs.csv: {sorted(missing)}")
    ids = [row["job_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate job_id values found in jobs.csv")
    return rows


def job_document(job: dict) -> str:
    """Text used to compare a resume with a job semantically."""
    return " ".join(
        str(job.get(field, ""))
        for field in ("job_title", "job_description", "required_skills", "preferred_skills")
    )


JOBS = load_jobs()
JOB_REQUIRED = {job["job_id"]: split_skills(job.get("required_skills")) for job in JOBS}
JOB_PREFERRED = {job["job_id"]: split_skills(job.get("preferred_skills")) for job in JOBS}
JOB_DOCUMENTS = tuple(job_document(job) for job in JOBS)
