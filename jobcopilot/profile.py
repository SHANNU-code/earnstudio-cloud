from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from .safety import scan_sensitive_identifiers


DEFAULT_PROFILE: dict[str, Any] = {
    "name": "",
    "email": "",
    "phone": "",
    "location": "",
    "linkedin": "",
    "nationality": "",
    "work_authorization": "Requires employer visa sponsorship",
    "languages": [
        {"language": "English", "level": "B2"},
        {"language": "Telugu", "level": "Native"},
    ],
    "education": [],
    "experience": [],
    "skills": [
        "Python",
        "SQL",
        "Excel",
        "Power BI",
        "IT support",
        "Hardware diagnostics",
        "Windows",
        "Data cleaning",
    ],
    "certificates": [],
    "preferences": {
        "target_roles": [
            "IT support",
            "service desk",
            "technical support",
            "junior data analyst",
            "business intelligence",
            "junior planner",
            "python developer",
        ],
        "countries": ["FI", "NL", "DE", "SE", "DK", "IE"],
        "min_match_score": 70,
        "remote_ok": True,
        "salary_min_eur_month": 3500,
    },
    "documents": {
        "cv": "",
        "cover_letter_template": "",
        "transcripts": [],
        "certificates": [],
    },
    "relocation": {
        "target_month": "2027-03",
        "target_country": "FI",
        "passport_valid_until": "",
        "needs_visa_sponsorship": True,
    },
}


def default_profile() -> dict[str, Any]:
    return deepcopy(DEFAULT_PROFILE)


def load_profile(path: Path | str) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Profile must be a JSON object")
    return data


def save_profile(profile: dict[str, Any], path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def validate_profile(profile: dict[str, Any]) -> list[str]:
    """Return human-readable issues. This is a checklist, not a legal check."""
    issues: list[str] = []

    for field in ("name", "email", "phone", "location"):
        if not str(profile.get(field, "")).strip():
            issues.append(f"Missing required profile field: {field}")

    email = str(profile.get("email", ""))
    if email and "@" not in email:
        issues.append("Email does not look like an email address")

    languages = profile.get("languages", [])
    if not isinstance(languages, list) or not languages:
        issues.append("Add at least one language")

    skills = profile.get("skills", [])
    if not isinstance(skills, list) or not skills:
        issues.append("Add at least one skill")

    preferences = profile.get("preferences", {})
    if not preferences.get("target_roles"):
        issues.append("Add at least one target role")
    if not preferences.get("countries"):
        issues.append("Add at least one target country")

    documents = profile.get("documents", {})
    if not documents.get("cv"):
        issues.append("Set documents.cv to the path of your canonical CV")
    if not documents.get("transcripts"):
        issues.append("Add transcript paths (needed for many permits and applications)")
    if not documents.get("certificates"):
        issues.append("Add certificate paths (or leave empty deliberately)")

    relocation = profile.get("relocation", {})
    if relocation.get("needs_visa_sponsorship") and not profile.get("nationality"):
        issues.append("Set nationality so eligibility checks are explicit")

    sensitive = scan_sensitive_identifiers(json.dumps(profile, ensure_ascii=False))
    if sensitive:
        issues.append(
            "Remove identity/bank numbers from the profile: "
            + ", ".join(sensitive)
            + ". Store document file paths only, never the numbers themselves."
        )

    return issues


def contact_conflicts(profiles: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Collect distinct values for fields that must have one canonical answer."""
    fields = ("name", "email", "phone", "location", "linkedin")
    result: dict[str, list[str]] = {}
    for field in fields:
        values = sorted(
            {
                str(profile.get(field, "")).strip()
                for profile in profiles
                if str(profile.get(field, "")).strip()
            }
        )
        if len(values) > 1:
            result[field] = values
    return result
