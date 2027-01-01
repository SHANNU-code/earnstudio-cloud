from __future__ import annotations

import re
from typing import Any

from .safety import has_blocking_flag, scan_red_flags, visa_signal


def _contains_term(text: str, term: str) -> bool:
    term = term.strip().lower()
    if not term:
        return False
    if len(term) <= 3 and term.isalnum():
        return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) is not None
    return term in text


def _language_requirements(text: str) -> list[str]:
    requirements: list[str] = []
    patterns = {
        "Finnish": r"\b(?:suomen|finnish)\b[^.\n]{0,40}\b(?:language|kieli|skill|taito|required|fluent|proficiency)\b|\b(?:fluent|strong|good)\b[^.\n]{0,30}\b(?:finnish|suomen)\b",
        "Dutch": r"\b(?:dutch|nederlands)\b[^.\n]{0,40}\b(?:language|required|fluent|proficiency)\b|\b(?:fluent|strong|good)\b[^.\n]{0,30}\b(?:dutch|nederlands)\b",
        "German": r"\b(?:german|deutsch)\b[^.\n]{0,40}\b(?:language|required|fluent|proficiency)\b",
        "Swedish": r"\b(?:swedish|svenska)\b[^.\n]{0,40}\b(?:language|required|fluent|proficiency)\b",
    }
    negation = re.compile(r"\b(?:not|no|without|isn't|is not|ei|inte)\b", re.IGNORECASE)
    for language, pattern in patterns.items():
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            window = text[max(0, match.start() - 25) : match.end() + 35]
            if negation.search(window):
                continue
            requirements.append(language)
            break
    return requirements


def _profile_languages(profile: dict[str, Any]) -> set[str]:
    result = set()
    for item in profile.get("languages", []):
        if isinstance(item, dict):
            result.add(str(item.get("language", "")).strip().lower())
        else:
            result.add(str(item).strip().lower())
    return result


def score_job(profile: dict[str, Any], job: dict[str, Any]) -> dict[str, Any]:
    """Return an explainable match score and safety summary.

    This is a triage aid. It never submits anything and never decides whether a
    person is eligible for a visa or a job.
    """
    title = str(job.get("title", ""))
    company = str(job.get("company", ""))
    location = str(job.get("location", ""))
    description = str(job.get("description", ""))
    text = " ".join([title, company, location, description]).lower()

    skills = [str(skill) for skill in profile.get("skills", []) if str(skill).strip()]
    matched_skills = [skill for skill in skills if _contains_term(text, skill)]
    missing_skills = [skill for skill in skills if skill not in matched_skills]

    target_roles = [
        str(role) for role in profile.get("preferences", {}).get("target_roles", []) if str(role).strip()
    ]
    role_hits = [role for role in target_roles if _contains_term(text, role)]

    red_flags = scan_red_flags(text)
    blocking = has_blocking_flag(red_flags)
    sponsorship = visa_signal(text)

    language_requirements = _language_requirements(text)
    known_languages = _profile_languages(profile)
    missing_languages = [
        language for language in language_requirements if language.lower() not in known_languages
    ]

    score = 20
    score += min(30, len(matched_skills) * 5)
    score += 20 if role_hits else 5
    score += {"positive": 20, "unknown": 8, "negative": 0}[sponsorship]

    if re.search(r"\b(?:bachelor|b\.?sc|degree|computer science|information technology)\b", text):
        score += 8
    if re.search(r"\b(?:remote|hybrid)\b", text):
        score += 4
    if missing_languages:
        score -= 15 * len(missing_languages)
    if any(flag["severity"] == "high" for flag in red_flags):
        score -= 25
    elif any(flag["severity"] == "medium" for flag in red_flags):
        score -= 10

    score = max(0, min(100, score))

    if blocking:
        recommendation = "skip"
    elif score >= int(profile.get("preferences", {}).get("min_match_score", 70)):
        recommendation = "apply"
    elif score >= 50:
        recommendation = "review"
    else:
        recommendation = "skip"

    notes: list[str] = []
    if sponsorship == "unknown":
        notes.append("No explicit visa sponsorship language: verify with the employer before applying.")
    if missing_languages:
        notes.append(
            "Posting appears to require "
            + ", ".join(missing_languages)
            + "; confirm whether the role is workable in English."
        )
    if not role_hits:
        notes.append("No exact target-role keyword found; read the responsibilities carefully.")
    if blocking:
        notes.append("A high-severity eligibility red flag was found. Do not spend time applying unless it is clarified.")

    return {
        "score": score,
        "recommendation": recommendation,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "role_hits": role_hits,
        "sponsorship": sponsorship,
        "language_requirements": language_requirements,
        "missing_languages": missing_languages,
        "red_flags": red_flags,
        "notes": notes,
    }
