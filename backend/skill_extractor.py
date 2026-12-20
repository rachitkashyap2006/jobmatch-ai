"""Evidence-based skill extraction against a maintained skill vocabulary.

The vocabulary is the built-in list below plus every skill that appears in the
job catalog, so anything the recommender can ask for can also be detected.

Matching rules (all covered by tests):

* Separator tolerant: ``scikit-learn``, ``scikit learn`` and ``sklearn`` all
  normalise to one canonical skill, and ``CI/CD``, ``A/B Testing`` and
  ``Agile/Scrum`` are found despite punctuation.
* Longest match wins: ``Looker Studio`` does not also report ``Looker``,
  ``Node.js`` does not also report ``JavaScript``, ``C++`` does not report ``C``.
* Words that are also ordinary English (``Go``, ``R``, ``C``, ``Excel``,
  ``React``) are only accepted with supporting context, so "go to market" or
  "strive to excel" never create a skill.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

_BASE_SKILLS = {
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go",
    "Rust", "R", "SQL", "NoSQL", "HTML", "CSS", "React", "Node.js",
    "pandas", "NumPy", "SciPy", "scikit-learn", "TensorFlow", "PyTorch",
    "Keras", "XGBoost", "LightGBM", "Matplotlib", "Seaborn", "Plotly",
    "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
    "Statistics", "Data Analysis", "Data Science", "Data Visualization",
    "Data Engineering", "Data Cleaning", "Feature Engineering",
    "Model Evaluation", "Model Deployment", "MLOps", "Model Monitoring",
    "OpenCV", "spaCy", "NLTK",
    "Hugging Face Transformers", "Embeddings", "Sentence Transformers",
    "Information Retrieval", "Text Classification", "Named Entity Recognition",
    "Prompt Engineering", "LLM Fine-tuning", "RAG", "Vector Databases",
    "FastAPI", "Flask", "Django", "REST APIs", "API Design", "Microservices",
    "SQLAlchemy", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis",
    "Apache Spark", "Airflow", "Kafka", "ETL Pipelines", "dbt", "Snowflake",
    "BigQuery", "Redshift", "Databricks", "Data Warehousing", "Data Modeling",
    "Docker", "Kubernetes", "Git", "GitHub Actions", "CI/CD", "Linux",
    "AWS", "Azure", "GCP", "Terraform", "Jupyter", "pytest", "Unit Testing",
    "Power BI", "Tableau", "Looker Studio", "Excel", "Google Analytics",
    "A/B Testing", "Hypothesis Testing", "KPI Reporting", "Dashboard Design",
    "Data Storytelling", "Business Analysis", "Business Process Modeling",
    "Requirements Gathering", "Stakeholder Management", "Documentation",
    "User Stories", "JIRA", "Agile/Scrum", "Process Mapping", "UAT",
    "Gap Analysis", "Cost-Benefit Analysis", "Business Case Development",
    "Presentation Skills", "Communication", "Written Communication",
    "Verbal Communication", "Teamwork", "Leadership", "Mentoring",
    "Problem Solving", "Critical Thinking", "Time Management", "Adaptability",
    "Collaboration", "Attention to Detail", "Creativity", "Ownership",
    "Customer Service", "Project Management", "Figma", "DAX", "D3.js",
    "YOLO", "ONNX", "MLflow", "Feature Stores", "Convolutional Neural Networks",
    "Object Detection", "Image Classification", "Image Segmentation",
    "Data Augmentation", "Video Analytics", "TensorRT", "Albumentations",
    "Celery", "RabbitMQ", "JWT Authentication", "Apache Hadoop", "Parquet",
    "Clustering", "Time Series Forecasting", "Experiment Design",
    "Causal Inference", "Bayesian Methods", "Sentiment Analysis", "Elasticsearch",
    "Google Sheets", "Looker", "SAS", "SPSS", "MATLAB", "PowerPoint",
    "Microsoft Office", "Salesforce", "SAP", "QuickBooks", "Canva",
}

# alias -> canonical. Aliases only normalise genuinely identical technologies;
# related-but-different tools (TensorFlow/PyTorch, Tableau/Power BI) stay
# distinct and are handled as *transferable* skills in skill_gap.py.
_ALIASES = {
    "py": "Python",
    "python3": "Python",
    "js": "JavaScript",
    "ecmascript": "JavaScript",
    "ts": "TypeScript",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "node": "Node.js",
    "reactjs": "React",
    "react js": "React",
    "react.js": "React",
    "golang": "Go",
    "rstudio": "R",
    "r programming": "R",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "scikit_learn": "scikit-learn",
    "scikit": "scikit-learn",
    "powerbi": "Power BI",
    "power-bi": "Power BI",
    "ms power bi": "Power BI",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "mongo": "MongoDB",
    "mongo db": "MongoDB",
    "big query": "BigQuery",
    "google bigquery": "BigQuery",
    "amazon web services": "AWS",
    "amazon aws": "AWS",
    "microsoft azure": "Azure",
    "google cloud platform": "GCP",
    "google cloud": "GCP",
    "k8s": "Kubernetes",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "advanced excel": "Excel",
    "ms powerpoint": "PowerPoint",
    "microsoft powerpoint": "PowerPoint",
    "powerpoint": "PowerPoint",
    "ms office": "Microsoft Office",
    "office 365": "Microsoft Office",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "ml": "Machine Learning",
    "deep-learning": "Deep Learning",
    "dl": "Deep Learning",
    "cnn": "Convolutional Neural Networks",
    "cnns": "Convolutional Neural Networks",
    "huggingface": "Hugging Face Transformers",
    "hugging face": "Hugging Face Transformers",
    "transformers library": "Hugging Face Transformers",
    "sbert": "Sentence Transformers",
    "llm fine tuning": "LLM Fine-tuning",
    "fine-tuning llms": "LLM Fine-tuning",
    "retrieval augmented generation": "RAG",
    "retrieval-augmented generation": "RAG",
    "vector database": "Vector Databases",
    "vector db": "Vector Databases",
    "vector dbs": "Vector Databases",
    "rest api": "REST APIs",
    "restful api": "REST APIs",
    "restful apis": "REST APIs",
    "restful": "REST APIs",
    "rest": "REST APIs",
    "api development": "API Design",
    "jwt": "JWT Authentication",
    "ci cd": "CI/CD",
    "cicd": "CI/CD",
    "continuous integration": "CI/CD",
    "github action": "GitHub Actions",
    "apache airflow": "Airflow",
    "apache kafka": "Kafka",
    "pyspark": "Apache Spark",
    "spark": "Apache Spark",
    "hadoop": "Apache Hadoop",
    "etl": "ETL Pipelines",
    "etl pipeline": "ETL Pipelines",
    "data pipelines": "ETL Pipelines",
    "data viz": "Data Visualization",
    "data visualisation": "Data Visualization",
    "visualization": "Data Visualization",
    "eda": "Data Analysis",
    "exploratory data analysis": "Data Analysis",
    "data analytics": "Data Analysis",
    "data wrangling": "Data Cleaning",
    "data preprocessing": "Data Cleaning",
    "data preparation": "Data Cleaning",
    "ab testing": "A/B Testing",
    "a b testing": "A/B Testing",
    "split testing": "A/B Testing",
    "ab tests": "A/B Testing",
    "a/b tests": "A/B Testing",
    "statistical testing": "Hypothesis Testing",
    "timeseries forecasting": "Time Series Forecasting",
    "time series analysis": "Time Series Forecasting",
    "forecasting": "Time Series Forecasting",
    "ner": "Named Entity Recognition",
    "agile": "Agile/Scrum",
    "scrum": "Agile/Scrum",
    "agile scrum": "Agile/Scrum",
    "unit tests": "Unit Testing",
    "unit test": "Unit Testing",
    "unittest": "Unit Testing",
    "google data studio": "Looker Studio",
    "data studio": "Looker Studio",
    "gsheets": "Google Sheets",
    "jira software": "JIRA",
    "atlassian jira": "JIRA",
    "user acceptance testing": "UAT",
    "business process modelling": "Business Process Modeling",
    "process modeling": "Business Process Modeling",
    "bpmn": "Business Process Modeling",
    "cost benefit analysis": "Cost-Benefit Analysis",
    "cba": "Cost-Benefit Analysis",
    "requirements analysis": "Requirements Gathering",
    "requirement gathering": "Requirements Gathering",
    "requirements elicitation": "Requirements Gathering",
    "stakeholder engagement": "Stakeholder Management",
    "stakeholder communication": "Stakeholder Management",
    "communication skills": "Communication",
    "written communication skills": "Written Communication",
    "verbal communication skills": "Verbal Communication",
    "public speaking": "Presentation Skills",
    "presentation": "Presentation Skills",
    "problem-solving": "Problem Solving",
    "problem solving skills": "Problem Solving",
    "analytical thinking": "Critical Thinking",
    "team work": "Teamwork",
    "team player": "Teamwork",
    "team leadership": "Leadership",
    "leading teams": "Leadership",
    "mentorship": "Mentoring",
    "coaching": "Mentoring",
    "documenting": "Documentation",
    "technical documentation": "Documentation",
    "wire framing": "Wireframing",
    "wireframes": "Wireframing",
    "system architecture": "System Design",
    "distributed systems": "System Design",
    "microservice": "Microservices",
    "micro services": "Microservices",
    "mlflow": "MLflow",
    "ml ops": "MLOps",
    "model serving": "Model Deployment",
    "deploying models": "Model Deployment",
    "image recognition": "Image Classification",
    "semantic segmentation": "Image Segmentation",
    "yolov5": "YOLO",
    "yolov8": "YOLO",
    "opencv python": "OpenCV",
    "cv2": "OpenCV",
}

# Skills whose canonical name is also an everyday word or a single letter.
# They are only accepted when the surrounding context confirms a technology.
_AMBIGUOUS = {"Go", "R", "C", "Excel", "React", "Rust"}

_SOFT_SKILLS = {
    "Adaptability", "Attention to Detail", "Collaboration", "Communication",
    "Critical Thinking", "Creativity", "Customer Service", "Leadership",
    "Mentoring", "Ownership", "Presentation Skills", "Problem Solving",
    "Project Management", "Stakeholder Management", "Teamwork",
    "Time Management", "Verbal Communication", "Written Communication",
}

# Short or ambiguous aliases that must be written exactly like this. "ML" is
# Machine Learning, but "ml" is a unit of volume and "Rest" is a verb.
_EXACT_FORMS = {
    "ml": ("ML",),
    "dl": ("DL",),
    "ner": ("NER",),
    "cba": ("CBA",),
    "cnn": ("CNN",),
    "cnns": ("CNNs", "CNNS"),
    "eda": ("EDA",),
    "rest": ("REST",),
    "node": ("Node",),
    "spark": ("Spark",),
    "py": ("py", "PY"),
    "js": ("JS", "js"),
    "ts": ("TS",),
}


def _skill_key(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", value.casefold()).strip()


def _load_catalog() -> dict[str, str]:
    skills = set(_BASE_SKILLS)
    jobs_path = Path(__file__).resolve().parent / "data" / "claude_dataset" / "jobs.csv"
    if jobs_path.exists():
        with jobs_path.open(encoding="utf-8-sig", newline="") as file:
            for job in csv.DictReader(file):
                for column in ("required_skills", "preferred_skills"):
                    skills.update(
                        skill.strip()
                        for skill in job.get(column, "").split(";")
                        if skill.strip()
                    )

    canonical_by_key = {_skill_key(skill): skill for skill in skills}
    for alias, canonical in _ALIASES.items():
        canonical_by_key[_skill_key(alias)] = canonical
        canonical_by_key.setdefault(_skill_key(canonical), canonical)
    return canonical_by_key


_CANONICAL_BY_KEY = _load_catalog()
# Duplicate vocabulary entries (e.g. "Hadoop" from jobs.csv) collapse onto the
# canonical spelling used for aliases.
_CANONICAL_NAMES = frozenset(_CANONICAL_BY_KEY.values())

_SEP = r"[\s\-_/]*"
_LEFT = r"(?<![A-Za-z0-9])(?<![A-Za-z0-9]\.)"
_RIGHT = r"(?![A-Za-z0-9#])(?!\+)(?!\.[A-Za-z0-9])"


def _phrase_regex(phrase: str) -> str:
    tokens = phrase.split()
    return _SEP.join(re.escape(token) for token in tokens)


def _build_patterns():
    patterns = []
    for key, canonical in _CANONICAL_BY_KEY.items():
        if not key:
            continue
        exact_forms = _EXACT_FORMS.get(key)
        is_canonical_key = key == _skill_key(canonical)
        ambiguous = canonical in _AMBIGUOUS and is_canonical_key
        if exact_forms:
            body = "(?:" + "|".join(_phrase_regex(f) for f in exact_forms) + ")"
            flags = 0
        elif ambiguous:
            # Keep the canonical capitalisation ("Go", "R", "Excel").
            body = _phrase_regex(re.sub(r"[^A-Za-z0-9+#.]+", " ", canonical).strip())
            flags = 0
        else:
            body = _phrase_regex(key)
            flags = re.I
        patterns.append((re.compile(f"{_LEFT}{body}{_RIGHT}", flags), canonical, ambiguous))
    # Longest phrases first so "Looker Studio" claims its span before "Looker".
    patterns.sort(key=lambda item: len(item[0].pattern), reverse=True)
    return patterns


_SKILL_PATTERNS = _build_patterns()

_DELIMITERS = set(",;:/|•*()[]&")
_LANGUAGE_PREPOSITIONS = re.compile(
    r"(?:\b(?:in|with|using|and|or|of|plus|via|learn(?:ed|ing)?|write|writing|"
    r"wrote|use|used|knowledge of|proficient in|experience in)\s+)$",
    re.I,
)
_LANGUAGE_FOLLOWERS = re.compile(
    r"^\s*(?:programming|language|lang|code|scripts?|services?|microservices?|"
    r"routines?|modules?|developer|concurrency|backend|libraries|package)\b",
    re.I,
)
_EXCEL_BLOCKERS = {
    "in", "at", "as", "with", "under", "within", "on", "to", "by", "beyond",
    "over", "through", "during", "while", "when",
}
_REACT_BLOCKERS = {"to", "as", "quickly", "well", "positively", "swiftly", "calmly"}
_FOLLOWING_WORD = re.compile(r"^\s+([A-Za-z]+)")
_NOT_A_LANGUAGE_FOLLOWERS = {
    "to", "ahead", "live", "forward", "back", "through", "over", "the",
    "market", "figure", "on", "off", "out", "after", "between",
}


def _context_ok(canonical: str, text: str, start: int, end: int) -> bool:
    """Context checks for skills that are also ordinary words or letters."""
    before = text[:start]
    after = text[end:]
    prev_char = before.rstrip()[-1:] if before.rstrip() else ""
    prev_at_line_start = not before.rstrip(" \t") or before.rstrip(" \t").endswith("\n")
    next_char = after.lstrip(" \t")[:1]
    next_at_line_end = not after.lstrip(" \t") or after.lstrip(" \t").startswith("\n")
    left_delimited = prev_at_line_start or prev_char in _DELIMITERS
    right_delimited = next_at_line_end or next_char in _DELIMITERS or next_char == "."

    if canonical in {"Go", "R", "C", "Rust"}:
        if left_delimited and right_delimited:
            return True
        if _LANGUAGE_PREPOSITIONS.search(before):
            follower = _FOLLOWING_WORD.match(after)
            next_word = follower.group(1).casefold() if follower else ""
            if right_delimited or next_word not in _NOT_A_LANGUAGE_FOLLOWERS:
                return True
        if _LANGUAGE_FOLLOWERS.match(after) and (left_delimited or not prev_char):
            return True
        # "(R)", "R," handled above; "Go-to-market" / "go to" rejected.
        return False

    follower = _FOLLOWING_WORD.match(after)
    next_word = follower.group(1).casefold() if follower else ""
    if canonical == "Excel":
        return next_word not in _EXCEL_BLOCKERS
    if canonical == "React":
        return next_word not in _REACT_BLOCKERS
    if canonical == "Spark":
        return True
    return True


def normalize_skill(skill: str) -> str:
    """Return a canonical skill name without merging merely related skills."""
    normalized_key = _skill_key(skill)
    return _CANONICAL_BY_KEY.get(normalized_key, skill.strip())


_SENTENCE_BOUNDARY = re.compile(r"[\n|;!?]+|\.(?=\s|$)")


def _find_skill_spans(text: str):
    """Yield (canonical, start, end) for accepted, non-overlapping matches."""
    taken: list[tuple[int, int]] = []

    def overlaps(start, end):
        return any(start < t_end and end > t_start for t_start, t_end in taken)

    found = []
    for pattern, canonical, ambiguous in _SKILL_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if overlaps(start, end):
                continue
            if ambiguous and not _context_ok(canonical, text, start, end):
                continue
            taken.append((start, end))
            found.append((canonical, start, end))
    return found


def extract_skills_with_evidence(text):
    """Extract known skills and retain the original text that supports each one."""
    if not isinstance(text, str) or not text.strip():
        return []

    boundaries = [(m.start(), m.end()) for m in _SENTENCE_BOUNDARY.finditer(text)]

    def evidence_for(start, end):
        left = max((b_end for _, b_end in boundaries if b_end <= start), default=0)
        right = min((b_start for b_start, _ in boundaries if b_start >= end), default=len(text))
        evidence = text[left:right].strip()
        if len(evidence) > 240:
            window_left = max(left, start - 100)
            window_right = min(right, end + 140)
            evidence = text[window_left:window_right].strip()
        return evidence or text[start:end]

    found: dict[str, dict] = {}
    for canonical, start, end in sorted(_find_skill_spans(text), key=lambda x: x[1]):
        found.setdefault(
            canonical, {"skill": canonical, "evidence": evidence_for(start, end)}
        )
    return sorted(found.values(), key=lambda item: item["skill"].casefold())


def extract_skills(text):
    """Extract canonical skill names; kept as the simple legacy interface."""
    return [item["skill"] for item in extract_skills_with_evidence(text)]


_PREFERRED_MARKER = re.compile(
    r"\b(?:preferred(?:\s+(?:skills|qualifications|requirements))?|"
    r"nice[\s\-]+to[\s\-]+have|good[\s\-]+to[\s\-]+have|bonus(?:\s+skills|\s+points)?|"
    r"desirable|a\s+plus|is\s+a\s+plus|advantageous)\s*[:\-]",
    re.I,
)


def extract_job_requirements(text):
    """Split recognized job skills into required and preferred groups."""
    if not isinstance(text, str) or not text.strip():
        return {"required_skills": [], "preferred_skills": []}

    marker = _PREFERRED_MARKER.search(text)
    required_text = text[:marker.start()] if marker else text
    preferred_text = text[marker.start():] if marker else ""
    return {
        "required_skills": extract_skills(required_text),
        "preferred_skills": extract_skills(preferred_text),
    }


def skill_category(skill):
    return "soft" if normalize_skill(skill) in _SOFT_SKILLS else "technical"


def known_skill_names():
    """All canonical skill names the extractor can recognise."""
    return sorted(_CANONICAL_NAMES, key=str.casefold)
