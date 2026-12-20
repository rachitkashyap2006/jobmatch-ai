"""Exact, transferable and missing skill matching.

Transfer credit is a *heuristic*, not learned from data. Two kinds of
relationship give partial credit and are always reported as partial (never as
an exact match), so the candidate can see why:

* ``related_tool``: interchangeable alternatives (Tableau <-> Power BI).
* ``implied_by``: a specific tool that demonstrates a broader concept
  (PostgreSQL -> SQL, PyTorch -> Deep Learning).

Credits are deliberately conservative. Edit the tables below to tune them.
"""

from __future__ import annotations

from skill_extractor import normalize_skill

# Explicit pairwise credits take precedence over cluster defaults.
TRANSFERABLE_SKILLS = {
    "Tableau": {"Power BI": 0.45, "Looker Studio": 0.4},
    "Power BI": {"Tableau": 0.45, "Looker Studio": 0.4},
    "Looker Studio": {"Tableau": 0.4, "Power BI": 0.4},
    "PyTorch": {"TensorFlow": 0.35},
    "TensorFlow": {"PyTorch": 0.35},
    "Excel": {"Google Sheets": 0.6},
    "Google Sheets": {"Excel": 0.6},
    "A/B Testing": {"Experiment Design": 0.55, "Hypothesis Testing": 0.35},
    "Experiment Design": {"A/B Testing": 0.55},
    "Hypothesis Testing": {"A/B Testing": 0.35},
}

_RELATED_CLUSTERS = [
    ({"Tableau", "Power BI", "Looker Studio", "Looker"}, 0.4),
    ({"PyTorch", "TensorFlow", "Keras"}, 0.4),
    ({"Flask", "FastAPI", "Django"}, 0.5),
    ({"AWS", "Azure", "GCP"}, 0.5),
    ({"Snowflake", "BigQuery", "Redshift"}, 0.5),
    ({"PostgreSQL", "MySQL", "SQLite"}, 0.7),
    ({"Apache Spark", "Databricks"}, 0.5),
    ({"Kafka", "RabbitMQ"}, 0.4),
    ({"spaCy", "NLTK"}, 0.5),
    ({"XGBoost", "LightGBM"}, 0.7),
    ({"Matplotlib", "Seaborn", "Plotly"}, 0.6),
    ({"Process Mapping", "Business Process Modeling"}, 0.7),
    ({"User Stories", "Requirements Gathering"}, 0.4),
    ({"Unit Testing", "pytest"}, 0.7),
    ({"API Design", "REST APIs"}, 0.6),
    ({"Model Deployment", "MLOps"}, 0.5),
    ({"Written Communication", "Verbal Communication", "Communication"}, 0.6),
]

# required concept -> {tool that demonstrates it: credit}
_IMPLIED_BY = {
    "SQL": {"PostgreSQL": 0.8, "MySQL": 0.8, "SQLite": 0.8, "BigQuery": 0.7,
            "Snowflake": 0.7, "Redshift": 0.7},
    "NoSQL": {"MongoDB": 0.8, "Redis": 0.7, "Elasticsearch": 0.5},
    "Machine Learning": {"scikit-learn": 0.7, "XGBoost": 0.7, "LightGBM": 0.7,
                         "Deep Learning": 0.7, "PyTorch": 0.6, "TensorFlow": 0.6,
                         "Keras": 0.6},
    "Deep Learning": {"PyTorch": 0.75, "TensorFlow": 0.75, "Keras": 0.75,
                      "Convolutional Neural Networks": 0.75},
    "NLP": {"spaCy": 0.7, "NLTK": 0.7, "Hugging Face Transformers": 0.7,
            "Named Entity Recognition": 0.7, "Text Classification": 0.7,
            "Sentiment Analysis": 0.7},
    "Computer Vision": {"OpenCV": 0.7, "YOLO": 0.7, "Object Detection": 0.7,
                        "Image Classification": 0.7, "Image Segmentation": 0.7,
                        "Convolutional Neural Networks": 0.6},
    "Data Visualization": {"Tableau": 0.7, "Power BI": 0.7, "Looker Studio": 0.7,
                           "Matplotlib": 0.7, "Seaborn": 0.7, "Plotly": 0.7,
                           "D3.js": 0.7, "Dashboard Design": 0.6},
    "Data Analysis": {"pandas": 0.6, "Excel": 0.4, "SQL": 0.4},
    "Statistics": {"Hypothesis Testing": 0.6, "Bayesian Methods": 0.6,
                   "Causal Inference": 0.6, "A/B Testing": 0.5},
    "CI/CD": {"GitHub Actions": 0.7},
    "REST APIs": {"FastAPI": 0.7, "Flask": 0.6, "Django": 0.6},
    "Data Warehousing": {"Snowflake": 0.7, "BigQuery": 0.7, "Redshift": 0.7},
    "ETL Pipelines": {"Airflow": 0.6, "dbt": 0.5},
    "Embeddings": {"Sentence Transformers": 0.8},
    "Data Engineering": {"Apache Spark": 0.5, "Airflow": 0.5, "Kafka": 0.4},
    "Microservices": {"Docker": 0.3, "Kubernetes": 0.4},
    "Python": {"pandas": 0.5, "NumPy": 0.5, "FastAPI": 0.5, "Flask": 0.5,
               "Django": 0.5, "scikit-learn": 0.5, "PyTorch": 0.5},
}

_RELATIONSHIP = {}  # (required, candidate) -> "related_tool" | "implied_by"


def _build_transfer_table():
    table = {required: dict(options) for required, options in TRANSFERABLE_SKILLS.items()}
    for required, options in table.items():
        for candidate in options:
            _RELATIONSHIP[(required, candidate)] = "related_tool"
    for members, credit in _RELATED_CLUSTERS:
        for required in members:
            for candidate in members - {required}:
                if candidate not in table.setdefault(required, {}):
                    table[required][candidate] = credit
                    _RELATIONSHIP[(required, candidate)] = "related_tool"
    for required, options in _IMPLIED_BY.items():
        for candidate, credit in options.items():
            existing = table.setdefault(required, {})
            if candidate not in existing or existing[candidate] < credit:
                existing[candidate] = credit
                _RELATIONSHIP[(required, candidate)] = "implied_by"
    return table


TRANSFER_TABLE = _build_transfer_table()


def _normalized_set(skills):
    return {normalize_skill(skill) for skill in skills}


def match_required_skills(candidate_skills, required_skills):
    """Return (exact_matches, partial_matches, missing) for required skills."""
    candidates = _normalized_set(candidate_skills)
    matched, partially_matched, missing = [], [], []

    for required in dict.fromkeys(normalize_skill(skill) for skill in required_skills):
        if required in candidates:
            matched.append(required)
            continue
        possible = [
            (candidate, credit)
            for candidate, credit in TRANSFER_TABLE.get(required, {}).items()
            if candidate in candidates
        ]
        if possible:
            candidate, credit = max(possible, key=lambda item: (item[1], item[0]))
            partially_matched.append({
                "required_skill": required,
                "candidate_skill": candidate,
                "transferability": credit,
                "relationship": _RELATIONSHIP.get((required, candidate), "related_tool"),
            })
        else:
            missing.append(required)
    return matched, partially_matched, missing


def analyze_skill_gap(candidate_skills, required_skills):
    matched, _, missing = match_required_skills(candidate_skills, required_skills)
    return set(matched), set(missing)
