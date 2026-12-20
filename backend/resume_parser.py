"""Turn raw resume text into an evidence-based candidate profile.

Design goals
------------
* Work on text from many PDF layouts (one column, sidebars, one-line exports).
* Group lines into *entries* (one job, one project, one degree) instead of
  treating every bullet as a record.
* Report only what the resume supports: years of experience come from explicit
  statements or dated ranges, never from a guess. Missing information produces
  a data-quality warning, not an invented value.
* Keep the response schema stable: older keys are unchanged, new keys are
  additive.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime

from pdf_text import extract_text_from_pdf, normalize_text  # noqa: F401  (re-exported)
from skill_extractor import (
    extract_skills_with_evidence,
    normalize_skill,
    skill_category,
)

# --------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------

_SECTION_LABELS = {
    "summary": "summary",
    "professional summary": "summary",
    "career summary": "summary",
    "executive summary": "summary",
    "profile": "summary",
    "professional profile": "summary",
    "about me": "summary",
    "about": "summary",
    "objective": "summary",
    "career objective": "summary",
    "technical skills": "skills",
    "technical proficiency": "skills",
    "technical expertise": "skills",
    "core competencies": "skills",
    "key skills": "skills",
    "skills": "skills",
    "skills and tools": "skills",
    "skills and technologies": "skills",
    "tools and technologies": "skills",
    "technologies": "skills",
    "areas of expertise": "skills",
    "expertise": "skills",
    "soft skills": "soft_skills",
    "interpersonal skills": "soft_skills",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "relevant experience": "experience",
    "career history": "experience",
    "employment history": "experience",
    "employment": "experience",
    "work history": "experience",
    "professional background": "experience",
    "internship": "internships",
    "internships": "internships",
    "internship experience": "internships",
    "industrial training": "internships",
    "projects": "projects",
    "key projects": "projects",
    "selected projects": "projects",
    "selected work": "projects",
    "academic projects": "projects",
    "relevant projects": "projects",
    "project experience": "projects",
    "personal projects": "projects",
    "education": "education",
    "education and training": "education",
    "academic background": "education",
    "academic qualifications": "education",
    "academics": "education",
    "certifications": "certifications",
    "certification": "certifications",
    "certificates": "certifications",
    "licenses": "certifications",
    "licenses and certifications": "certifications",
    "courses": "certifications",
    "achievements": "extras",
    "awards": "extras",
    "honors": "extras",
    "publications": "extras",
    "volunteering": "extras",
    "volunteer experience": "extras",
    "extracurricular activities": "extras",
    "activities": "extras",
    "interests": "extras",
    "hobbies": "extras",
    "languages": "extras",
    "references": "extras",
    "declaration": "extras",
}
# A heading that carries inline body text ("SKILLS: Python") is only accepted
# for the major sections, so a skills sub-label such as "Languages: Python,
# Java" is never mistaken for the spoken-languages section.
_INLINE_BODY_HEADINGS = {
    label for label, name in _SECTION_LABELS.items()
    if name != "extras" and label not in {"about", "expertise", "courses"}
}

_SECTION_PATTERN = "|".join(
    re.escape(label) for label in sorted(_SECTION_LABELS, key=len, reverse=True)
)
_FUZZY_HEADING_STEMS = (
    (("internship",), "internships"),
    (("experience", "employment"), "experience"),
    (("project",), "projects"),
    (("education", "academic"), "education"),
    (("skill", "competenc", "technolog", "proficienc", "tools"), "skills"),
    (("certif", "licen"), "certifications"),
    (("summary", "profile", "objective"), "summary"),
    (("achievement", "award", "publication", "volunteer", "interest", "hobb"), "extras"),
)
_DECORATION_RE = re.compile(r"^[\s\-–—_=*•▪●#■□|:.~]+|[\s\-–—_=*•▪●#■□|:.~]+$")


def _heading_key(line: str) -> str:
    key = _DECORATION_RE.sub("", line)
    key = key.replace("&", " and ")
    key = re.sub(r"\s+", " ", key).strip().casefold()
    return key


def _match_heading(line: str):
    """Return (section_name, inline_body) when the line is a section heading."""
    stripped = line.strip()
    if not stripped:
        return None

    key = _heading_key(stripped)
    if len(stripped) <= 140 and key in _SECTION_LABELS:
        return _SECTION_LABELS[key], ""

    inline = re.match(
        rf"^\W*({_SECTION_PATTERN})\s*(?::|\s-\s|\s–\s|\s—\s)\s*(.+)$",
        stripped,
        re.I,
    )
    if inline and inline.group(1).casefold() in _INLINE_BODY_HEADINGS:
        return _SECTION_LABELS[inline.group(1).casefold()], inline.group(2).strip()

    # ALL-CAPS short lines such as "WORK EXPERIENCE & INTERNSHIPS".
    letters = re.sub(r"[^A-Za-z]", "", stripped)
    words = key.split()
    if (
        letters
        and len(stripped) <= 140
        and stripped.upper() == stripped
        and len(words) <= 5
        and not re.search(r"\d", stripped)
    ):
        for stems, name in _FUZZY_HEADING_STEMS:
            if any(stem in key for stem in stems):
                return name, ""
    return None


def _is_single_line_export(text: str) -> bool:
    """One-line exports (``Profile - ... | Skills: ... || Entry``) need legacy splitting."""
    return text.count("\n") < 6 and len(text) > 300


def _prepare_lines(text: str):
    cleaned = normalize_text(text)
    single_line = _is_single_line_export(cleaned)
    if single_line:
        cleaned = re.sub(
            rf"\s+(?=(?:{_SECTION_PATTERN})\s*(?::|-\s))",
            "\n",
            cleaned,
            flags=re.I,
        )
        cleaned = re.sub(r"\s*\|\|?\s*", "\n", cleaned)
        cleaned = re.sub(r"\s+[•▪●]\s+", "\n", cleaned)
    return cleaned, single_line


def _split_resume_sections(text):
    """Return ({section: [lines]}, is_single_line_export)."""
    cleaned, single_line = _prepare_lines(text)
    sections = defaultdict(list)
    current = "other"
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        heading = _match_heading(line)
        if heading:
            current = heading[0]
            if heading[1]:
                sections[current].append(heading[1])
            continue
        sections[current].append(line)
    return dict(sections), single_line


# --------------------------------------------------------------------------
# Dates and durations
# --------------------------------------------------------------------------

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_MONTH_NUMBERS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_DATE_RANGE_RE = re.compile(
    rf"(?:(?P<sm>{_MONTH})\.?,?\s+|(?P<sn>0?[1-9]|1[0-2])[/.]\s?)?"
    r"(?P<sy>(?:19|20)\d{2})"
    r"\s*(?:-|–|—|to|until|till)\s*"
    rf"(?:(?:(?P<em>{_MONTH})\.?,?\s+|(?P<en>0?[1-9]|1[0-2])[/.]\s?)?"
    r"(?P<ey>(?:19|20)\d{2})(?!\d)"
    r"|(?P<ey2>\d{2})(?![\d%])"
    r"|(?P<present>present|current|now|ongoing|till\s+date|today|date))",
    re.I,
)
_MONTHS_STINT_RE = re.compile(r"\b(\d{1,2})[\s-]*months?\b", re.I)
_YEARS_EXPERIENCE_RE = re.compile(
    r"\b(?P<years>\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)"
    r"(?:\s+of\s+(?:professional\s+|relevant\s+|work\s+|industry\s+)?experience"
    r"|\s+(?:professional\s+|business\s+|work\s+|industry\s+)?experience"
    r"|\s+as\b)",
    re.I,
)


def _month_number(name, numeric):
    if name:
        return _MONTH_NUMBERS[name[:3].casefold()]
    if numeric:
        return int(numeric)
    return None


def _parse_range(match, now):
    """Return (start_index, end_index) in months, or None for invalid ranges."""
    start_year = int(match.group("sy"))
    start_month = _month_number(match.group("sm"), match.group("sn"))

    if match.group("present"):
        end_year, end_month = now.year, (now.month if start_month else None)
    elif match.group("ey2"):
        end_year = start_year // 100 * 100 + int(match.group("ey2"))
        end_month = None
    else:
        end_year = int(match.group("ey"))
        end_month = _month_number(match.group("em"), match.group("en"))

    if end_year < start_year or end_year > now.year + 1:
        return None

    if start_month and end_month:
        # Both months known: inclusive month count.
        start_index = start_year * 12 + start_month
        end_index = end_year * 12 + end_month + 1
    else:
        # Year-level evidence only: count whole years conservatively.
        start_index = start_year * 12 + (start_month or 1) - 1
        end_index = end_year * 12 + (end_month or 1) - 1
    if end_index < start_index:
        return None
    return start_index, end_index


def _format_date(year, month):
    return f"{year}-{month:02d}" if month else str(year)


def _entry_dates(text, now):
    """Parse the first valid date range: (start, end, (start_idx, end_idx)) or None."""
    for match in _DATE_RANGE_RE.finditer(text):
        interval = _parse_range(match, now)
        if interval is None:
            continue
        start_year = int(match.group("sy"))
        start = _format_date(start_year, _month_number(match.group("sm"), match.group("sn")))
        if match.group("present"):
            end = "present"
        elif match.group("ey2"):
            end = str(start_year // 100 * 100 + int(match.group("ey2")))
        else:
            end = _format_date(
                int(match.group("ey")),
                _month_number(match.group("em"), match.group("en")),
            )
        return start, end, interval
    return None


def _merged_months(intervals):
    if not intervals:
        return 0
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return sum(end - start for start, end in merged)


# --------------------------------------------------------------------------
# Entry grouping
# --------------------------------------------------------------------------

_ROLE_KEYWORDS = (
    "engineer", "developer", "analyst", "scientist", "intern", "internship",
    "manager", "consultant", "architect", "lead", "associate", "trainee",
    "researcher", "designer", "administrator", "specialist", "officer",
    "executive", "coordinator", "assistant", "director", "programmer",
    "tester", "apprentice", "head", "founder", "freelance", "technician",
    "statistician", "strategist", "owner", "fellow", "representative",
)
_ROLE_KEYWORD_RE = re.compile(r"\b(?:" + "|".join(_ROLE_KEYWORDS) + r")s?\b", re.I)
_INTERN_RE = re.compile(r"\b(?:intern|internship|trainee|apprentice)\b", re.I)
_BULLET_RE = re.compile(r"^\s*(?:[•▪●◦‣∙·➢➤►▸❖*]|-\s|–\s|—\s)")
_IRREGULAR_VERBS = {
    "built", "led", "ran", "wrote", "drove", "grew", "made", "won", "set",
    "taught", "took", "gave", "got", "began", "chose", "spoke", "sold", "cut",
    "put", "held", "kept", "met", "sent", "spent", "found", "brought",
}
_ORG_KEYWORD_RE = re.compile(
    r"\b(?:university|college|institute|school|academy|polytechnic|iit|nit|iiit|"
    r"iim|bits|faculty|campus)\b",
    re.I,
)


def _is_bullet(line):
    return bool(_BULLET_RE.match(line))


def _strip_bullet(line):
    return _BULLET_RE.sub("", line, count=1).strip()


def _starts_with_action_verb(line):
    words = re.findall(r"[A-Za-z]+", line[:40])
    if not words:
        return False
    first = words[0].casefold()
    return first in _IRREGULAR_VERBS or (len(first) > 3 and first.endswith("ed"))


def _header_like(line, kind="experience"):
    """Is this line plausibly the title/header of a job or project?"""
    if _is_bullet(line):
        return False
    words = line.split()
    if (
        kind == "projects"
        and len(words) <= 8
        and line[:1].isupper()
        and not line.endswith((".", ","))
        and not _starts_with_action_verb(line)
    ):
        return True  # short capitalised title line, e.g. "Churn Predictor"
    has_date = bool(_DATE_RANGE_RE.search(line))
    has_role = bool(_ROLE_KEYWORD_RE.search(line))
    if len(words) > 16 and not has_date:
        return False
    if line[:1].islower():
        return False
    if line.endswith(".") and not has_date:
        return False
    if _starts_with_action_verb(line) and not (has_role and len(words) <= 8):
        return False
    return has_date or has_role or bool(
        re.search(r"\s(?:at|@)\s|\s[|–—]\s|\s-\s|^[A-Z][^,]{1,40},\s*[A-Z]", line)
    )


def _group_entries(lines, kind, single_line):
    """Group a section's lines into entries: [{"header": [...], "body": [...]}]."""
    if single_line:
        entries = []
        for line in lines:
            parts = (
                re.split(r";\s+(?=[A-Z])", line) if kind == "education" else [line]
            )
            entries.extend(
                {"header": [part], "body": []} for part in parts if part.strip()
            )
        return entries

    entries = []
    current = None
    for line in lines:
        if kind == "certifications":
            entries.append({"header": [_strip_bullet(line)], "body": []})
            continue
        if _is_bullet(line):
            if current is None:
                current = {"header": [], "body": []}
                entries.append(current)
            current["body"].append(_strip_bullet(line))
            continue

        if kind == "education":
            has_degree = bool(_DEGREE_RE.search(line))
            current_has_degree = current is not None and any(
                _DEGREE_RE.search(item) for item in current["header"]
            )
            new_entry = current is None or (
                current_has_degree
                and (has_degree or bool(_ORG_KEYWORD_RE.search(line)))
                and not current["body"]
            )
            if new_entry:
                current = {"header": [line], "body": []}
                entries.append(current)
            else:
                current["body" if current["body"] else "header"].append(line)
            continue

        header_like = _header_like(line, kind)
        if current is None:
            current = {
                "header": [line] if header_like else [],
                "body": [] if header_like else [line],
            }
            entries.append(current)
            continue

        header_text = " ".join(current["header"])
        header_has_date = bool(_DATE_RANGE_RE.search(header_text))
        if header_like:
            line_has_date = bool(_DATE_RANGE_RE.search(line))
            if (
                kind == "projects"      # a project title is always a single line
                or current["body"]
                or (header_has_date and line_has_date)
                or not current["header"]
            ):
                current = {"header": [line], "body": []}
                entries.append(current)
            elif len(current["header"]) < 3:
                current["header"].append(line)
            else:
                current["body"].append(line)
        else:
            current["body"].append(line)
    return entries


# --------------------------------------------------------------------------
# Entry -> record
# --------------------------------------------------------------------------

_DEGREE_WORDS = (
    r"Ph\.?\s?D\.?|doctorate|"
    r"master(?:'s|s)?(?:\s+degree|\s+of\s+[A-Za-z]+)?|"
    r"bachelor(?:'s|s)?(?:\s+degree|\s+of\s+[A-Za-z]+)?|"
    r"post[\s-]?graduate(?:\s+diploma)?|diploma|"
    r"associate(?:'s)?(?:\s+degree)?|higher secondary|high school|"
    r"secondary school|intermediate|12th|10th"
)
_DEGREE_ABBREVIATIONS = (
    r"B\.?\s?(?:Tech|Sc|E|Com|A|S|Des|Arch|Ed|Pharm)\b\.?|"
    r"M\.?\s?(?:Tech|Sc|E|Com|A|S|Des|Arch|Ed|Pharm|BA|CA|Phil)\b\.?|"
    r"BCA|MCA|BBA|MBA|BSc|MSc|BTech|MTech|LLB|LLM|MBBS|PGDM|PGDBM"
)
_DEGREE_RE = re.compile(
    rf"(?<![A-Za-z])(?:(?i:{_DEGREE_WORDS})|{_DEGREE_ABBREVIATIONS})(?![A-Za-z])"
)
_EDU_LEVELS = (
    ("doctorate", re.compile(r"ph\.?\s?d|doctorate", re.I)),
    ("masters", re.compile(
        r"^(?:M\.?\s?[A-Za-z]|master|post[\s-]?graduate|MBA|MCA|MSc|MTech|LLM|PGD)", re.I)),
    ("bachelors", re.compile(
        r"^(?:B\.?\s?[A-Za-z]|bachelor|BCA|BBA|LLB|MBBS|BSc|BTech|associate)", re.I)),
    ("diploma", re.compile(r"diploma", re.I)),
    ("secondary", re.compile(r"secondary|high school|intermediate|12th|10th", re.I)),
)
_LEVEL_RANK = {"doctorate": 5, "masters": 4, "bachelors": 3, "diploma": 2, "secondary": 1}
_GRADE_RE = re.compile(
    r"\b(?:CGPA|GPA|percentage|score)\s*[:\-]?\s*"
    r"(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*%?)",
    re.I,
)
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_DATE_PAREN_RE = re.compile(r"\([^()]*(?:\([^()]*\))?[^()]*\)")


def _education_level(degree):
    if not degree:
        return None
    degree = degree.strip()
    for level, pattern in _EDU_LEVELS:
        if pattern.search(degree):
            return level
    return None


def _drop_date_parentheses(match):
    text = match.group(0)
    if _YEAR_RE.search(text) or _MONTHS_STINT_RE.search(text):
        return " "
    return text


def _clean_header_text(text):
    text = _DATE_RANGE_RE.sub(" ", text)
    text = _DATE_PAREN_RE.sub(_drop_date_parentheses, text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t,:;|–—-")


def _role_and_organization(header_text):
    text = _clean_header_text(header_text)
    # In one-line exports the header runs into body text after "): " or ": ".
    text = re.split(r":\s+", text, maxsplit=1)[0]
    parts = [
        part.strip()
        for part in re.split(r"\s+(?:at|@)\s+|\s*[|–—•]\s*|,\s+|\s+-\s+", text)
        if part.strip()
    ]
    if not parts:
        return None, None
    role = next((part for part in parts if _ROLE_KEYWORD_RE.search(part)), None)
    if role is None:
        role = parts[0] if len(parts) == 1 else None
    organization = next((part for part in parts if part != role), None)
    if role and len(role) > 80:
        role = role[:80].rstrip()
    return role, organization


def _entry_skills(text):
    return [item["skill"] for item in extract_skills_with_evidence(text)][:12]


def _evidence_text(entry):
    return " ".join([*entry["header"], *entry["body"]]).strip()


def _work_record(entry, now):
    header = " ".join(entry["header"])
    evidence = _evidence_text(entry)
    # Header lines stay separate ("Role" / "Company, City  dates") for parsing.
    role, organization = _role_and_organization(" | ".join(entry["header"]))
    dates = _entry_dates(header, now) or _entry_dates(evidence, now)
    stint = None if dates else _MONTHS_STINT_RE.search(header)
    stint_months = int(stint.group(1)) if stint else 0
    record = {
        "role": role,
        "organization": organization,
        "start": dates[0] if dates else None,
        "end": dates[1] if dates else None,
        "duration_months": (
            dates[2][1] - dates[2][0] if dates else (stint_months or None)
        ),
        "skills": _entry_skills(evidence),
        "evidence": evidence,
    }
    return record, (dates[2] if dates else None), stint_months


def _project_record(entry):
    header = entry["header"][0] if entry["header"] else (
        entry["body"][0] if entry["body"] else ""
    )
    name = re.split(r"\s+[-–—:|]\s+|\s*\(|\s*\|\s*", header, maxsplit=1)[0]
    name = name.strip(" •-–—:")
    evidence = _evidence_text(entry)
    return {
        "name": name[:80] or None,
        "skills": _entry_skills(evidence),
        "evidence": evidence,
    }


def _education_record(entry):
    evidence = _evidence_text(entry)
    separated = " | ".join([*entry["header"], *entry["body"]])
    degree_match = _DEGREE_RE.search(evidence)
    degree = degree_match.group(0) if degree_match else None
    field = None
    if degree_match:
        field_match = re.match(
            r"\s*(?:in|of|-|–|—|,)?\s*([A-Za-z&][A-Za-z&\s]{2,60}?)"
            r"(?:\s*[,(|–—-]|\s+\d{4}|$)",
            evidence[degree_match.end():],
        )
        if field_match and not _ORG_KEYWORD_RE.search(field_match.group(1)):
            field = field_match.group(1).strip()
    institution = None
    undated = _DATE_RANGE_RE.sub(" ", separated)
    for part in re.split(r"\s*[,|–—;]\s*|\s+-\s+", undated):
        if _ORG_KEYWORD_RE.search(part):
            institution = _YEAR_RE.sub("", part)
            institution = re.sub(r"\(\s*\)", "", institution)
            institution = re.sub(r"\s+", " ", institution).strip(" ()")
            break
    years = [int(item) for item in _YEAR_RE.findall(evidence)]
    grade = _GRADE_RE.search(evidence)
    return {
        "degree": degree,
        "level": _education_level(degree),
        "field": field,
        "institution": institution[:100] if institution else None,
        "start_year": min(years) if len(years) > 1 else None,
        "end_year": max(years) if years else None,
        "grade": grade.group(1).strip() if grade else None,
        "evidence": evidence,
    }


def _certification_record(entry):
    text = _evidence_text(entry)
    return {"name": text, "evidence": text}


def _reported_years(text):
    return [
        float(match.group("years"))
        for match in _YEARS_EXPERIENCE_RE.finditer(text)
        if float(match.group("years")) <= 50
    ]


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

_LISTED_SKILL_NOISE = {
    "and", "or", "the", "etc", "others", "other", "english", "hindi", "tools",
    "languages", "frameworks", "libraries", "databases", "cloud", "platforms",
    "technologies", "skills", "technical", "soft",
}


def _unrecognized_listed_skills(skill_lines, recognized):
    """Items in the Skills section the vocabulary does not know (not scored)."""
    recognized_keys = {item.casefold() for item in recognized}
    seen, result = set(), []
    for line in skill_lines:
        body = line.split(":", 1)[1] if ":" in line[:40] else line
        for token in re.split(r"[,;|•*/]|\s{2,}", body):
            token = token.strip(" .()-–")
            key = token.casefold()
            if (
                token
                and token[0].isalpha()
                and len(token) <= 30
                and len(token.split()) <= 3
                and key not in recognized_keys
                and key not in _LISTED_SKILL_NOISE
                and normalize_skill(token) == token
                and key not in seen
            ):
                seen.add(key)
                result.append(token)
    return result[:25]


def _empty_profile(warning):
    return {
        "candidate_level": "unknown",
        "experience_years": None,
        "work_experience_years": 0.0,
        "internship_years": 0.0,
        "highest_education": None,
        "education": [],
        "work_experience": [],
        "internships": [],
        "technical_skills": [],
        "soft_skills": [],
        "other_listed_skills": [],
        "certifications": [],
        "projects": [],
        "data_quality_warnings": [warning],
    }


def build_candidate_profile(text, now=None):
    if not isinstance(text, str) or not text.strip():
        return _empty_profile("No readable resume text was provided.")

    now = now or datetime.now()
    sections, single_line = _split_resume_sections(text)

    def group(name, kind):
        return _group_entries(sections.get(name, []), kind, single_line)

    experience_entries = group("experience", "experience")
    internship_entries = group("internships", "internships")
    project_entries = group("projects", "projects")
    education_entries = group("education", "education")
    certification_entries = group("certifications", "certifications")

    work_experience, internships = [], []
    work_intervals, internship_intervals = [], []
    extra_work_months = extra_internship_months = 0

    for entry in experience_entries:
        record, interval, stint_months = _work_record(entry, now)
        # Internships are often listed under "Experience"; classify by title.
        is_internship = bool(
            _INTERN_RE.search(record["role"] or " ".join(entry["header"]))
        )
        if is_internship:
            internships.append(record)
            if interval:
                internship_intervals.append(interval)
            extra_internship_months += stint_months
        else:
            work_experience.append(record)
            if interval:
                work_intervals.append(interval)
            extra_work_months += stint_months
    for entry in internship_entries:
        record, interval, stint_months = _work_record(entry, now)
        internships.append(record)
        if interval:
            internship_intervals.append(interval)
        extra_internship_months += stint_months

    projects = [_project_record(entry) for entry in project_entries]
    education = [_education_record(entry) for entry in education_entries]
    certifications = [_certification_record(entry) for entry in certification_entries]

    work_years = (_merged_months(work_intervals) + extra_work_months) / 12
    internship_years = (
        _merged_months(internship_intervals) + extra_internship_months
    ) / 12
    inferred_total = work_years + internship_years * 0.5
    reported = _reported_years(text)
    available = reported + ([inferred_total] if inferred_total else [])
    experience_years = round(max(available), 1) if available else None

    # ---- skills with evidence ---------------------------------------------
    demonstrated_sections = {"experience", "internships", "projects", "certifications"}
    skills_by_name = {}
    skill_sections = list(sections.items())
    if not any(entries for _, entries in skill_sections):
        skill_sections.append(("other", [text]))
    for section_name, entries in skill_sections:
        for evidence_text in entries:
            for found in extract_skills_with_evidence(evidence_text):
                item = skills_by_name.setdefault(
                    found["skill"],
                    {
                        "skill": found["skill"],
                        "category": skill_category(found["skill"]),
                        "demonstrated": False,
                        "evidence": [],
                    },
                )
                if section_name in demonstrated_sections:
                    item["demonstrated"] = True
                evidence = {"section": section_name, "text": found["evidence"]}
                if evidence not in item["evidence"] and len(item["evidence"]) < 6:
                    item["evidence"].append(evidence)

    skills = sorted(skills_by_name.values(), key=lambda item: item["skill"].casefold())
    technical_skills = [item for item in skills if item["category"] == "technical"]
    soft_skills = [item for item in skills if item["category"] == "soft"]
    other_listed = _unrecognized_listed_skills(sections.get("skills", []), skills_by_name)

    # ---- level --------------------------------------------------------------
    has_student_evidence = bool(
        re.search(r"\b(?:student|fresher|recent graduate|new graduate)\b", text, re.I)
    ) or bool(education)
    role_evidence = " ".join(
        [
            *sections.get("summary", []),
            *((r.get("role") or r.get("evidence", "")) for r in work_experience),
        ]
    )
    if experience_years is not None and experience_years >= 3:
        candidate_level = "experienced"
    elif experience_years is not None and experience_years >= 1:
        candidate_level = "junior"
    elif internships and not work_experience and (
        experience_years is None or experience_years < 1
    ):
        candidate_level = "intern"
    elif work_experience:
        if re.search(r"\b(?:senior|lead|principal|staff|experienced)\b", role_evidence, re.I):
            candidate_level = "experienced"
        elif re.search(r"\b(?:junior|associate|trainee|entry.level)\b", role_evidence, re.I):
            candidate_level = "junior"
        else:
            candidate_level = "unknown"
    elif internships:
        candidate_level = "intern"
    elif has_student_evidence or projects:
        candidate_level = "fresher"
    else:
        candidate_level = "unknown"

    levels = [item["level"] for item in education if item.get("level")]
    highest_education = max(levels, key=_LEVEL_RANK.get) if levels else None

    warnings = []
    if not technical_skills:
        warnings.append("No technical skills could be verified from the resume text.")
    if not any(item["degree"] for item in education):
        warnings.append("No explicit degree evidence was found.")
    if not work_experience and not internships:
        warnings.append("No work experience or internship evidence was found.")
    if experience_years is None:
        warnings.append("Years of experience could not be determined from explicit evidence.")
    if not projects:
        warnings.append("No project evidence was found.")
    if len(text.strip()) < 120:
        warnings.append("The resume text is short; profile and match confidence may be limited.")
    if len(sections) <= 1 and len(text.strip()) >= 120:
        warnings.append(
            "No section headings were recognised; the layout may be unusual, "
            "so some details could be missing."
        )

    return {
        "candidate_level": candidate_level,
        "experience_years": experience_years,
        "work_experience_years": round(work_years, 1),
        "internship_years": round(internship_years, 1),
        "highest_education": highest_education,
        "education": education,
        "work_experience": work_experience,
        "internships": internships,
        "technical_skills": technical_skills,
        "soft_skills": soft_skills,
        "other_listed_skills": other_listed,
        "certifications": certifications,
        "projects": projects,
        "data_quality_warnings": warnings,
    }
