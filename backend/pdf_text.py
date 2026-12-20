"""Robust text extraction for resume PDFs.

Resumes come from Word, Google Docs, LaTeX, Canva and many other tools, and
their PDFs order text very differently (multi-column sidebars, text boxes,
ligatures, letter-spaced headings). No single extractor is best everywhere, so
this module runs several, scores each result on how resume-like it looks, and
keeps the best one. Scanned (image-only) PDFs are detected and reported rather
than silently returning empty text.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

LOGGER = logging.getLogger(__name__)

MIN_TEXT_CHARS = 40

# Section words used only to *score* candidate extractions.
_HEADING_WORDS = re.compile(
    r"^\s*(?:summary|profile|objective|skills|technical skills|experience|"
    r"work experience|professional experience|employment|education|projects|"
    r"internships?|certifications?|achievements|awards)\s*:?\s*$",
    re.I | re.M,
)


class PdfExtractionError(ValueError):
    """A PDF could not be turned into usable text.

    ``code`` is stable and machine readable; ``str(error)`` is safe to show to
    the end user (it never contains file contents or internal paths).
    """

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class ExtractionResult:
    text: str
    method: str
    pages: int
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------

_BULLET_CHARS = "•▪●◦‣∙·■□➢➤►▸❖✓✔*"
_BULLET_LINE_RE = re.compile(rf"^\s*[{re.escape(_BULLET_CHARS)}\-–—]\s+")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_PAGE_NUMBER_RE = re.compile(
    r"^\s*(?:page\s*)?\d{1,2}\s*(?:/|of)\s*\d{1,2}\s*$|^\s*page\s+\d{1,2}\s*$",
    re.I,
)
# "S K I L L S" style letter-spaced headings.
_SPACED_LETTERS_RE = re.compile(r"^(?:[A-Za-z]\s){3,}[A-Za-z]$")


def normalize_text(text: str) -> str:
    """Clean extraction artefacts while preserving line structure."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    text = text.replace("\u00a0", " ").replace("\t", " ")
    text = text.replace("\ufffd", "")

    lines = []
    for raw in text.split("\n"):
        line = re.sub(r" {2,}", " ", raw).strip()
        if _SPACED_LETTERS_RE.match(line):
            line = line.replace(" ", "")
        if _PAGE_NUMBER_RE.match(line):
            continue
        line = _BULLET_LINE_RE.sub("• ", line)
        lines.append(line)

    # Re-join words hyphenated across a line break ("classi-" / "fication").
    joined: list[str] = []
    for line in lines:
        if (
            joined
            and joined[-1].endswith("-")
            and re.search(r"[a-z]-$", joined[-1])
            and line[:1].islower()
        ):
            joined[-1] = joined[-1][:-1] + line
        else:
            joined.append(line)

    text = "\n".join(joined)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _drop_repeated_page_lines(pages: list[str]) -> list[str]:
    """Remove running headers/footers that repeat on every page."""
    if len(pages) < 2:
        return pages
    counts: Counter[str] = Counter()
    for page in pages:
        for line in {item.strip() for item in page.splitlines() if item.strip()}:
            counts[line] += 1
    repeated = {
        line for line, count in counts.items()
        if count == len(pages) and len(line) < 80
    }
    if not repeated:
        return pages
    return [
        "\n".join(line for line in page.splitlines() if line.strip() not in repeated)
        for page in pages
    ]


# --------------------------------------------------------------------------
# Quality scoring
# --------------------------------------------------------------------------

def score_text(text: str) -> float:
    """Heuristic "does this look like a correctly ordered resume" score."""
    if not text:
        return 0.0
    words = re.findall(r"[A-Za-z0-9+#.]+", text)
    lines = [line for line in text.splitlines() if line.strip()]
    if not words or not lines:
        return 0.0
    headings = len(_HEADING_WORDS.findall(text))
    # Interleaved columns put section headings directly under each other
    # ("SKILLS" / "EXPERIENCE"), which a correctly ordered resume rarely does.
    heading_flags = [bool(_HEADING_WORDS.fullmatch(line.strip())) for line in lines]
    stacked_headings = sum(
        1 for a, b in zip(heading_flags, heading_flags[1:]) if a and b
    )
    single_char_lines = sum(1 for line in lines if len(line.strip()) == 1)
    glued = len(re.findall(r"[a-z][A-Z][a-z]", text))  # "WorkExperience"
    score = (
        min(len(words), 800) / 40
        + headings * 4
        - stacked_headings * 5
        - single_char_lines * 1.5
        - glued * 0.2
    )
    return max(score, 0.0)


# --------------------------------------------------------------------------
# Extractors
# --------------------------------------------------------------------------

def _extract_pypdf(reader: PdfReader, max_pages: int) -> list[str]:
    pages = []
    for page in reader.pages[:max_pages]:
        try:
            pages.append(page.extract_text() or "")
        except Exception as error:  # pypdf raises many exception types
            LOGGER.debug("pypdf page extraction failed: %s", type(error).__name__)
            pages.append("")
    return pages


def _extract_pdfminer(pdf_bytes: bytes, max_pages: int) -> list[str]:
    try:
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LAParams, LTTextContainer
    except ImportError:
        return []

    laparams = LAParams(line_margin=0.4, boxes_flow=0.3, detect_vertical=False)
    pages: list[str] = []
    try:
        for layout in extract_pages(
            BytesIO(pdf_bytes), laparams=laparams, maxpages=max_pages
        ):
            boxes = [
                element.get_text().strip("\n")
                for element in layout
                if isinstance(element, LTTextContainer)
            ]
            pages.append("\n".join(box for box in boxes if box.strip()))
    except Exception as error:  # pdfminer raises many exception types
        LOGGER.debug("pdfminer extraction failed: %s", type(error).__name__)
        return []
    return pages


def extract_pdf_document(
    pdf_bytes: bytes, max_pages: int = 12
) -> ExtractionResult:
    """Extract and normalise text from PDF bytes, or raise PdfExtractionError."""
    if not pdf_bytes:
        raise PdfExtractionError("empty_file", "The file is empty.")
    if not pdf_bytes.lstrip()[:1024].startswith(b"%PDF-") and b"%PDF-" not in pdf_bytes[:1024]:
        raise PdfExtractionError(
            "not_a_pdf", "The uploaded file is not a valid PDF document."
        )

    try:
        reader = PdfReader(BytesIO(pdf_bytes))
        if reader.is_encrypted:
            try:
                decrypted = reader.decrypt("")
            except Exception:
                decrypted = 0
            if not decrypted:
                raise PdfExtractionError(
                    "encrypted",
                    "This PDF is password protected. Remove the password and "
                    "upload it again.",
                )
        page_count = len(reader.pages)
    except PdfExtractionError:
        raise
    except (PdfReadError, ValueError, OSError, KeyError, TypeError, RecursionError):
        raise PdfExtractionError(
            "corrupt_pdf",
            "The PDF could not be read. It may be corrupted; try exporting it "
            "again.",
        ) from None

    if page_count == 0:
        raise PdfExtractionError("empty_pdf", "The PDF contains no pages.")
    if page_count > max_pages:
        raise PdfExtractionError(
            "too_many_pages",
            f"The PDF has {page_count} pages; resumes up to {max_pages} pages "
            "are supported.",
        )

    candidates: dict[str, list[str]] = {
        "pypdf": _extract_pypdf(reader, max_pages),
        "pdfminer": _extract_pdfminer(pdf_bytes, max_pages),
    }

    best_method, best_text, best_score = "", "", -1.0
    for method, pages in candidates.items():
        if not any(page.strip() for page in pages):
            continue
        cleaned = normalize_text(
            "\n".join(_drop_repeated_page_lines([normalize_text(p) for p in pages]))
        )
        score = score_text(cleaned)
        if score > best_score:
            best_method, best_text, best_score = method, cleaned, score

    if len(best_text) < MIN_TEXT_CHARS:
        raise PdfExtractionError(
            "no_text_layer",
            "No readable text was found. The PDF looks like a scan or image; "
            "export a text-based PDF from your editor (OCR is not supported).",
        )

    warnings = []
    if best_method != "pypdf":
        LOGGER.info("Using %s extraction (higher layout score).", best_method)
    return ExtractionResult(
        text=best_text, method=best_method, pages=page_count, warnings=warnings
    )


def extract_pdf_text(pdf_bytes: bytes, max_pages: int = 12) -> str:
    """Return the cleaned resume text (raises PdfExtractionError)."""
    return extract_pdf_document(pdf_bytes, max_pages=max_pages).text


def extract_text_from_pdf(file_path, max_pages: int = 12) -> str:
    """Convenience wrapper used by scripts: read a PDF from disk."""
    with open(file_path, "rb") as file:
        return extract_pdf_text(file.read(), max_pages=max_pages)
