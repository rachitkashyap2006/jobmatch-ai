"""Shared test helpers: build small PDF resumes with reportlab."""

from io import BytesIO

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

RESUME_LINES = [
    "PRIYA SHARMA",
    "priya@example.com",
    "SKILLS",
    "Python, SQL, pandas, scikit-learn, Power BI, Git",
    "EXPERIENCE",
    "Data Analyst Intern",
    "Acme Analytics   Jun 2023 - Aug 2023",
    "- Built Power BI dashboards from SQL data",
    "PROJECTS",
    "Churn Predictor - Trained scikit-learn models in Python",
    "EDUCATION",
    "B.Tech in Computer Science, AKTU University   2020 - 2024",
]


def make_pdf(lines):
    """Return PDF bytes with one text line per row."""
    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    y = 800
    for line in lines:
        page.drawString(40, y, line)
        y -= 16
    page.showPage()   # a page with no text at all behaves like a scanned resume
    page.save()
    return buffer.getvalue()


@pytest.fixture
def resume_pdf():
    return make_pdf(RESUME_LINES)
