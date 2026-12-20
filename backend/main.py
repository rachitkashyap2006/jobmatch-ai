"""FastAPI backend: resume analysis, job recommendations and learning videos.

Run from this folder with:  uvicorn main:app --reload
"""

import logging
import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

load_dotenv()

from catalog import JOBS
from learning_resources import MissingApiKeyError, YouTubeError, search_youtube
from live_jobs import LiveJobsError, derive_search_query, fetch_live_jobs
from pdf_text import PdfExtractionError, extract_pdf_text
from recommend_jobs import (
    aggregate_learning_priorities,
    get_recommender_metadata,
    load_model,
    recommend_jobs,
    recommend_live_jobs,
)
from recommendation_engine import enrich_priorities, recommend_skills
from resume_parser import build_candidate_profile
from skill_extractor import extract_job_requirements
from skill_gap import match_required_skills
from text_similarity import calculate_similarity

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("jobmatch")

# Load (or train) the ranking model now, so the first request is not slow.
load_model()

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_PDF_PAGES = 12
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app = FastAPI(title="Resume Analyzer and Job Matcher")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unexpected_error(request, error):
    """Never show Python error details to the user; log them for the developer."""
    LOGGER.exception("Unexpected error on %s", request.url.path)
    return JSONResponse({"detail": "Something went wrong on the server."}, status_code=500)


# --------------------------------------------------------------- helpers
def read_resume(resume: UploadFile) -> str:
    """Check the uploaded file and return the text inside the PDF."""
    name = (resume.filename or "").lower()
    content_type = (resume.content_type or "").lower()
    if not (name.endswith(".pdf") or "pdf" in content_type):
        raise HTTPException(status_code=415, detail="Please upload a PDF resume.")

    data = resume.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413, detail=f"File is too large. Maximum size is {MAX_UPLOAD_MB} MB."
        )

    try:
        return extract_pdf_text(data, max_pages=MAX_PDF_PAGES)
    except PdfExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


def skill_names(profile):
    return [
        item["skill"]
        for section in ("technical_skills", "soft_skills")
        for item in profile[section]
    ]


class LearningRequest(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=5)
    language: Literal["english", "hindi"] = "english"
    candidate_level: str | None = Field(default=None, max_length=30)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, skills):
        cleaned = [skill.strip() for skill in skills if skill.strip()]
        if not cleaned or any(len(skill) > 60 for skill in cleaned):
            raise ValueError("Give 1-5 skills of at most 60 characters each.")
        return list(dict.fromkeys(cleaned))


# ---------------------------------------------------------------- routes
@app.get("/")
def home():
    return {"message": "Resume Analyzer API is running"}


@app.get("/health")
def health():
    return {"status": "ok", "jobs_loaded": len(JOBS)}


@app.post("/analyze")
def analyze_resume(resume: UploadFile = File(...), job_description: str = Form(...)):
    """Compare a resume with one pasted job description."""
    job_description = job_description.strip()
    if len(job_description) < 20:
        raise HTTPException(status_code=400, detail="Please enter a longer job description.")
    if len(job_description) > 20000:
        raise HTTPException(status_code=413, detail="The job description is too long.")

    resume_text = read_resume(resume)
    profile = build_candidate_profile(resume_text)
    candidate_skills = skill_names(profile)

    requirements = extract_job_requirements(job_description)
    required = requirements["required_skills"]
    preferred = requirements["preferred_skills"]
    matched, partial, missing = match_required_skills(candidate_skills, required)
    pref_matched, pref_partial, pref_missing = match_required_skills(candidate_skills, preferred)

    # Skill score: exact matches count 1, related skills count their transfer credit.
    skill_score = 0.0
    if required:
        skill_score = (len(matched) + sum(p["transferability"] for p in partial)) / len(required) * 100
    text_score = calculate_similarity(resume_text, job_description)
    final_score = 0.6 * skill_score + 0.4 * text_score

    warnings = list(profile["data_quality_warnings"])
    if not required:
        warnings.append(
            "No known skills were found in the job description, so the skill score is 0. "
            "Paste the full requirements section."
        )

    return {
        "candidate_profile": profile,
        "candidate_skills": sorted(candidate_skills),
        "required_skills": sorted(required),
        "preferred_skills": sorted(preferred),
        "matched_skills": sorted(matched),
        "partially_matched_skills": partial,
        "missing_skills": sorted(missing),
        "matched_preferred_skills": sorted(pref_matched),
        "partially_matched_preferred_skills": pref_partial,
        "missing_preferred_skills": sorted(pref_missing),
        "skill_match_score": round(skill_score, 2),
        "semantic_similarity_score": round(text_score, 2),
        "final_match_score": round(final_score, 2),
        "score_weights": {"required_and_transferable_skills": 0.60, "text_similarity": 0.40},
        "recommendations": recommend_skills(
            missing, candidate_skills, partial, required,
            preferred_skills=preferred, candidate_level=profile["candidate_level"],
        ),
        "confidence": (
            "high" if len(candidate_skills) >= 5 and not warnings
            else "moderate" if len(candidate_skills) >= 2 else "low"
        ),
        "data_quality_warnings": warnings,
    }


@app.post("/recommend-jobs")
def get_job_recommendations(resume: UploadFile = File(...)):
    """Rank the job catalog for this resume and return the top 5."""
    resume_text = read_resume(resume)
    profile = build_candidate_profile(resume_text)
    jobs = recommend_jobs(resume_text, top_n=5, candidate_profile=profile)
    priorities = enrich_priorities(
        aggregate_learning_priorities(jobs), skill_names(profile), profile["candidate_level"]
    )
    return {
        "message": "Job recommendations generated successfully",
        "source_mode": "catalog",
        "candidate_profile": profile,
        "total_recommendations": len(jobs),
        "recommended_jobs": jobs,
        "learning_priorities": priorities,
        "recommender": get_recommender_metadata(),
        "confidence": jobs[0]["confidence"] if jobs else "low",
        "data_quality_warnings": profile["data_quality_warnings"],
    }


@app.post("/recommend-live-jobs")
def get_live_job_recommendations(
    resume: UploadFile = File(...),
    query: str = Form(""),
    location: str = Form(""),
):
    """Fetch real-world openings from free public APIs and return the top 5 matches."""
    if len(query) > 100:
        raise HTTPException(status_code=400, detail="Search query is too long.")
    if len(location) > 100:
        raise HTTPException(status_code=400, detail="Location filter is too long.")

    resume_text = read_resume(resume)
    profile = build_candidate_profile(resume_text)
    effective_query = derive_search_query(profile, query)

    try:
        fetched = fetch_live_jobs(query=effective_query, location=location)
    except LiveJobsError as error:
        raise HTTPException(status_code=502, detail=str(error)) from None

    jobs = recommend_live_jobs(
        resume_text, fetched["jobs"], top_n=5, candidate_profile=profile
    )
    priorities = enrich_priorities(
        aggregate_learning_priorities(jobs), skill_names(profile), profile["candidate_level"]
    )
    meta = {
        **get_recommender_metadata(),
        "catalog_size": fetched["total_fetched"],
        "note": "Live openings fetched from Remotive, Jobicy, and Arbeitnow. Scores are ranking signals, not hiring probabilities.",
    }
    return {
        "message": "Live job recommendations generated successfully",
        "source_mode": "live",
        "search_query_used": effective_query,
        "location_filter": location.strip(),
        "jobs_fetched": fetched["total_fetched"],
        "sources_checked": fetched["sources_checked"],
        "sources_status": fetched["sources_status"],
        "candidate_profile": profile,
        "total_recommendations": len(jobs),
        "recommended_jobs": jobs,
        "learning_priorities": priorities,
        "recommender": meta,
        "confidence": jobs[0]["confidence"] if jobs else "low",
        "data_quality_warnings": list(profile["data_quality_warnings"]) + fetched["warnings"],
    }


@app.post("/learning-resources")
def get_learning_resources(request: LearningRequest):
    """Find YouTube videos for each skill in the language the user chose."""
    level = {"fresher": "beginner", "intern": "beginner",
             "junior": "intermediate", "experienced": "intermediate"}.get(request.candidate_level)

    resources, notes, errors = {}, {}, {}
    for skill in request.skills:
        try:
            result = search_youtube(skill, language=request.language, level=level)
        except MissingApiKeyError:
            raise HTTPException(
                status_code=503,
                detail="YouTube videos are not set up. Add YOUTUBE_API_KEY to backend/.env.",
            ) from None
        except YouTubeError as error:
            resources[skill] = []
            errors[skill] = str(error)
            continue
        resources[skill] = result["videos"]
        if result["note"]:
            notes[skill] = result["note"]

    if len(errors) == len(request.skills):
        raise HTTPException(status_code=502, detail=next(iter(errors.values())))

    return {
        "language": request.language,
        "resources": resources,
        "notes": notes,
        "errors": errors,
    }
