"""Train the job ranking model.

Run from the backend folder:

    python train_model.py

What it does
1. Reads data/claude_dataset/training_pairs.csv (resume id, job id, label where
   0 = not relevant, 1 = partly relevant, 2 = highly relevant) and resumes.csv.
2. Turns every (resume, job) pair into 18 numbers (recommend_jobs.build_features).
3. Checks how good the model is on resumes it has NOT seen (5-fold cross
   validation grouped by resume) and compares it with the rule-based score.
4. Trains on all pairs and saves job_ranker.joblib.

The labels are synthetic (made by a rule-based generator), so the scores below
show the model works as intended, not how it would do on real hiring data.
"""

import csv
import os
import warnings

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold

import recommend_jobs as rj
from resume_parser import build_candidate_profile

warnings.filterwarnings("ignore")
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "claude_dataset")


def new_model():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=42)


def _read(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_training_data():
    """Return X (features), y (labels), groups (resume ids), rule (rule-based scores)."""
    resume_text = {r["resume_id"]: r["resume_text"] for r in _read("resumes.csv")}
    pairs_by_resume = {}
    for pair in _read("training_pairs.csv"):
        pairs_by_resume.setdefault(pair["resume_id"], []).append(pair)

    X, y, groups, rule = [], [], [], []
    for resume_id, pairs in pairs_by_resume.items():
        text = resume_text[resume_id]
        profile = build_candidate_profile(text)
        credits = rj._profile_skill_credits(profile)
        rows = {row["job"]["job_id"]: row for row in rj.compute_components(text, profile)}
        for pair in pairs:
            row = rows[pair["job_id"]]
            X.append(row["features"])
            y.append(int(pair["relevance_label"]))
            groups.append(resume_id)
            rule.append(rj.combine(row["components"]))
    return np.array(X), np.array(y), np.array(groups), np.array(rule)


def ndcg_at_5(scores, labels):
    order = np.argsort(-scores)[:5]
    dcg = sum((2 ** labels[i] - 1) / np.log2(rank + 2) for rank, i in enumerate(order))
    best = sorted(labels, reverse=True)[:5]
    ideal = sum((2 ** label - 1) / np.log2(rank + 2) for rank, label in enumerate(best))
    return dcg / ideal if ideal else 0.0


def ranking_metrics(scores, y, groups):
    """Average over resumes: NDCG@5, precision@5 (label 2) and recall@5 (label >= 1)."""
    ndcg, precision, recall = [], [], []
    for resume_id in np.unique(groups):
        mask = groups == resume_id
        s, labels = scores[mask], y[mask]
        top = np.argsort(-s)[:5]
        ndcg.append(ndcg_at_5(s, labels))
        precision.append(np.mean(labels[top] == 2))
        recall.append(np.sum(labels[top] >= 1) / max(np.sum(labels >= 1), 1))
    return {
        "ndcg@5": round(float(np.mean(ndcg)), 4),
        "precision@5": round(float(np.mean(precision)), 4),
        "recall@5": round(float(np.mean(recall)), 4),
    }


def expected_relevance(model, X):
    """Probability-weighted label (0..2), scaled to 0-100."""
    proba = model.predict_proba(X)
    return sum(proba[:, i] * label for i, label in enumerate(model.classes_)) / 2 * 100


def cross_validate(X, y, groups, rule):
    """Score the model only on resumes that were not used for training."""
    model_scores = np.zeros(len(y))
    for train, test in GroupKFold(n_splits=5).split(X, y, groups):
        model = new_model().fit(X[train], y[train])
        model_scores[test] = expected_relevance(model, X[test])
    blended = rj.MODEL_SHARE * model_scores + (1 - rj.MODEL_SHARE) * rule
    return {
        "rules only (old method)": ranking_metrics(rule, y, groups),
        "random forest only": ranking_metrics(model_scores, y, groups),
        "final (80% forest + 20% rules)": ranking_metrics(blended, y, groups),
    }


def train_and_save():
    """Train on all labeled pairs and save job_ranker.joblib. Returns the model."""
    X, y, groups, rule = load_training_data()
    model = new_model().fit(X, y)
    joblib.dump(model, rj.MODEL_PATH)
    return model


if __name__ == "__main__":
    print("Building features for the labeled pairs (about 10 seconds)...")
    X, y, groups, rule = load_training_data()
    print(f"{len(y)} pairs from {len(set(groups))} resumes\n")

    print("5-fold cross validation (test resumes are never seen in training):")
    for name, scores in cross_validate(X, y, groups, rule).items():
        print(f"  {name:32s} {scores}")

    model = new_model().fit(X, y)
    joblib.dump(model, rj.MODEL_PATH)
    print(f"\nModel trained on all pairs and saved to {rj.MODEL_PATH}")
    ranked = sorted(zip(rj.FEATURE_NAMES, model.feature_importances_), key=lambda x: -x[1])
    print("Most important features:", ", ".join(f"{n} ({v:.2f})" for n, v in ranked[:5]))
