"""Personalised learning roadmap for skill gaps.

Each gap (missing skill, or partially covered via a related skill) becomes a
roadmap item whose priority, explanation and prerequisites depend on the
specific job and on what the candidate already knows.
"""

from __future__ import annotations

from skill_extractor import normalize_skill
from skill_knowledge import skill_info

# Kept for backwards compatibility with earlier imports.
SKILL_RECOMMENDATIONS = {
    name: {"priority": 2, "prerequisites": info["prerequisites"], "learning_path": info["learning_path"]}
    for name in ("python", "sql", "pandas", "numpy", "scikit-learn", "machine learning",
                 "power bi", "docker", "nlp", "fastapi")
    for info in [skill_info(name)]
}

_FOUNDATION_LEVELS = {"fresher", "intern", "unknown", None}


def recommend_skills(
    missing_skills,
    candidate_skills,
    partially_matched=(),
    required_skills=None,
    preferred_skills=None,
    candidate_level=None,
):
    """Return roadmap items sorted by priority, then job importance."""
    candidates = {normalize_skill(skill) for skill in candidate_skills}
    required_order = [normalize_skill(skill) for skill in (required_skills or [])]
    preferred_order = [normalize_skill(skill) for skill in (preferred_skills or [])]
    partial_by_required = {item["required_skill"]: item for item in partially_matched}

    skills_to_learn = list(dict.fromkeys([
        *(normalize_skill(skill) for skill in missing_skills),
        *partial_by_required,
    ]))
    gap_set = set(skills_to_learn)

    items = []
    for skill in skills_to_learn:
        info = skill_info(skill)
        partial = partial_by_required.get(skill)
        is_required = skill in required_order
        position = required_order.index(skill) if is_required else None

        base_priority = (
            1 if is_required and position < 3 else 2 if is_required else 3
        )
        prerequisites_missing = [
            item for item in info["prerequisites"]
            if normalize_skill(item) not in candidates
        ]
        # A skill whose prerequisites are also gaps in this job must come after
        # them, so the prerequisites keep the higher (or equal) priority.
        blocked_by_gap = [item for item in prerequisites_missing if item in gap_set]

        if is_required:
            where = f"required skill #{position + 1} of {len(required_order)} for this role"
        elif skill in preferred_order:
            where = "listed as a preferred skill for this role"
        else:
            where = "relevant to this role"
        if partial:
            why = (
                f"Your {partial['candidate_skill']} experience transfers partially "
                f"({round(partial['transferability'] * 100)}%), but {skill} is {where}."
            )
            learning_path = (
                f"Bridge from {partial['candidate_skill']}: learn {skill}-specific "
                f"concepts and tooling. {info['learning_path']}"
            )
        else:
            why = f"{skill} is {where} and was not found on your resume."
            learning_path = info["learning_path"]

        notes = []
        if prerequisites_missing:
            notes.append("Learn first: " + ", ".join(prerequisites_missing))
        if candidate_level in _FOUNDATION_LEVELS and not partial and not prerequisites_missing:
            notes.append("Start with the fundamentals and finish one small project before going deeper.")

        items.append({
            "skill": skill,
            "priority": base_priority,
            "status": "partially_matched" if partial else "missing",
            "related_skill": partial["candidate_skill"] if partial else None,
            "category": info["category"],
            "learning_path": learning_path,
            "why": why,
            "first_steps": info["first_steps"],
            "practice_project": info["practice_project"],
            "prerequisites_missing": prerequisites_missing,
            "blocked_by_gaps": blocked_by_gap,
            "notes": notes,
            "guidance_curated": info["curated"],
        })

    def sort_key(item):
        skill = item["skill"]
        order = required_order.index(skill) if skill in required_order else len(required_order)
        return (item["priority"], len(item["blocked_by_gaps"]), order, skill.casefold())

    items.sort(key=sort_key)
    return items


def enrich_priorities(priorities, candidate_skills, candidate_level=None):
    """Attach learning guidance to cross-job priorities from the recommender."""
    candidates = {normalize_skill(skill) for skill in candidate_skills}
    enriched = []
    for item in priorities:
        info = skill_info(item["skill"])
        missing_prereqs = [
            p for p in info["prerequisites"] if normalize_skill(p) not in candidates
        ]
        enriched.append({
            **item,
            "category": info["category"],
            "learning_path": info["learning_path"],
            "first_steps": info["first_steps"],
            "practice_project": info["practice_project"],
            "prerequisites_missing": missing_prereqs,
            "guidance_curated": info["curated"],
        })
    return enriched
