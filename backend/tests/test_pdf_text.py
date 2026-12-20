import pytest

from pdf_text import PdfExtractionError, extract_pdf_text
from tests.conftest import make_pdf


def test_reads_text_from_pdf(resume_pdf):
    text = extract_pdf_text(resume_pdf)
    assert "SKILLS" in text and "Power BI" in text


def test_rejects_empty_file():
    with pytest.raises(PdfExtractionError) as error:
        extract_pdf_text(b"")
    assert error.value.code == "empty_file"


def test_rejects_file_that_is_not_a_pdf():
    with pytest.raises(PdfExtractionError) as error:
        extract_pdf_text(b"just some text, not a pdf")
    assert error.value.code == "not_a_pdf"


def test_rejects_corrupt_pdf():
    with pytest.raises(PdfExtractionError):
        extract_pdf_text(b"%PDF-1.4 this is broken")


def test_scanned_pdf_without_text_is_explained():
    with pytest.raises(PdfExtractionError) as error:
        extract_pdf_text(make_pdf([]))
    assert error.value.code == "no_text_layer"
    assert "scan" in str(error.value).lower()


def test_too_many_pages_is_rejected(resume_pdf):
    with pytest.raises(PdfExtractionError) as error:
        extract_pdf_text(resume_pdf, max_pages=0)
    assert error.value.code == "too_many_pages"
