"""Compare a resume with job text using TF-IDF and cosine similarity.

TF-IDF turns each text into a vector of word weights (rare words weigh more).
Cosine similarity then measures the angle between two vectors: 1 means the
texts use the same words in the same proportions, 0 means no words in common.
"""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from catalog import JOB_DOCUMENTS

_catalog_vectorizer = None
_catalog_matrix = None


def _new_vectorizer():
    return TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2),
        sublinear_tf=True,
        # keeps tokens such as c++, c#, node.js
        token_pattern=r"(?u)\b[A-Za-z0-9][A-Za-z0-9+#.]*\b",
    )


def _catalog_model():
    """Fit once on the job catalog and reuse (the catalog never changes)."""
    global _catalog_vectorizer, _catalog_matrix
    if _catalog_vectorizer is None:
        _catalog_vectorizer = _new_vectorizer()
        _catalog_matrix = _catalog_vectorizer.fit_transform(JOB_DOCUMENTS)
    return _catalog_vectorizer, _catalog_matrix


def calculate_similarities(query, documents):
    """Return one similarity in [0, 1] for each document."""
    query = query if isinstance(query, str) else ""
    documents = [d if isinstance(d, str) else "" for d in documents]
    if not documents or not query.strip():
        return [0.0] * len(documents)

    try:
        if tuple(documents) == JOB_DOCUMENTS:
            vectorizer, matrix = _catalog_model()
            scores = cosine_similarity(vectorizer.transform([query]), matrix)[0]
        else:
            # Fit on the catalog plus the two texts so that word weights make
            # sense even when only one job description is compared.
            corpus = [*JOB_DOCUMENTS, query, *documents]
            vectors = _new_vectorizer().fit_transform(corpus)
            start = len(JOB_DOCUMENTS)
            scores = cosine_similarity(vectors[start:start + 1], vectors[start + 1:])[0]
    except ValueError:  # "empty vocabulary": the text has no usable words
        return [0.0] * len(documents)
    return [float(score) for score in scores]


def calculate_similarity(resume_text, job_description):
    """Similarity between two texts as a percentage (0-100)."""
    return calculate_similarities(resume_text, [job_description])[0] * 100
