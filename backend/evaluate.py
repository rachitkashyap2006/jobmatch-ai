"""Print accuracy numbers for the main parts of the project.

Run from the backend folder:  python evaluate.py

The numbers come from the synthetic dataset in data/claude_dataset (200 resumes,
100 jobs, 2000 labeled pairs). Its labels were produced by a rule-based
generator, not by real recruiters, so treat the results as a sanity check and
not as a promise of real-world accuracy.
"""

import csv
import os
import warnings

import train_model
from resume_parser import build_candidate_profile
from skill_extractor import extract_skills, normalize_skill

warnings.filterwarnings("ignore")
DATA_DIR = train_model.DATA_DIR
EDUCATION = {
    "Bachelor's": "bachelors", "Pursuing Bachelor's": "bachelors",
    "Master's": "masters", "Pursuing Master's": "masters",
}


def read_resumes():
    with open(os.path.join(DATA_DIR, "resumes.csv"), encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def evaluate_skill_extraction(resumes):
    true_positive = false_positive = false_negative = 0
    for resume in resumes:
        expected = {normalize_skill(s.strip()) for s in resume["skills"].split(";") if s.strip()}
        found = set(extract_skills(resume["resume_text"]))
        true_positive += len(expected & found)
        false_positive += len(found - expected)
        false_negative += len(expected - found)
    precision = true_positive / (true_positive + false_positive)
    recall = true_positive / (true_positive + false_negative)
    f1 = 2 * precision * recall / (precision + recall)
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


def evaluate_parser(resumes):
    years_ok = education_ok = 0
    for resume in resumes:
        profile = build_candidate_profile(resume["resume_text"])
        found = profile["experience_years"] or 0      # "not found" means 0 years
        years_ok += abs(found - float(resume["years_experience"])) <= 1
        education_ok += profile["highest_education"] == EDUCATION[resume["education_level"]]
    return {
        "experience_years_within_1_year": round(years_ok / len(resumes), 3),
        "highest_education_correct": round(education_ok / len(resumes), 3),
    }


if __name__ == "__main__":
    resumes = read_resumes()
    print("Skill extraction  :", evaluate_skill_extraction(resumes))
    print("Resume parser     :", evaluate_parser(resumes))
    print("\nJob ranking (5-fold cross validation, test resumes unseen):")
    X, y, groups, rule = train_model.load_training_data()
    for name, scores in train_model.cross_validate(X, y, groups, rule).items():
        print(f"  {name:32s} {scores}")
