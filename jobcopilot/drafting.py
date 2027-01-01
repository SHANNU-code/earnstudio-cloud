from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .db import utc_now
from .jobs import get_job


def _value(profile: dict[str, Any], key: str, fallback: str = "[ADD]") -> str:
    value = str(profile.get(key, "")).strip()
    return value or fallback


def _education_line(profile: dict[str, Any]) -> str:
    education = profile.get("education", [])
    if not education:
        return "My academic background is in computer science. [ADD DEGREE AND DATES]"
    item = education[0]
    if isinstance(item, dict):
        degree = item.get("degree", "Degree")
        institution = item.get("institution", "")
        dates = item.get("dates", "")
        return f"I studied {degree}{' at ' + institution if institution else ''}{' (' + dates + ')' if dates else ''}."
    return str(item)


def cover_letter(profile: dict[str, Any], job: dict[str, Any], analysis: dict[str, Any] | None = None) -> str:
    analysis = analysis or {}
    title = str(job.get("title", "the role"))
    company = str(job.get("company", "your company")) or "your company"
    location = str(job.get("location", "")).strip()
    matched = analysis.get("matched_skills", [])
    skills_text = ", ".join(matched[:6]) if matched else ", ".join(profile.get("skills", [])[:6])
    languages = ", ".join(
        f"{item.get('language')} ({item.get('level')})"
        if isinstance(item, dict)
        else str(item)
        for item in profile.get("languages", [])
    )

    lines = [
        f"Dear Hiring Team at {company},",
        "",
        f"I am writing to apply for the {title} role{' in ' + location if location else ''}. "
        f"I am {_value(profile, 'name')}, a computer science candidate with hands-on experience in IT support, "
        "data cleaning, and practical automation.",
        "",
        "What I can contribute:",
        f"- Relevant technical skills: {skills_text or '[ADD SKILLS]'}.",
        "- Experience diagnosing hardware and software problems, configuring systems, and explaining technical issues clearly to non-technical users.",
        "- A structured working style: I document recurring problems, validate output, and prefer small verifiable steps over guesswork.",
        "",
        _education_line(profile),
        f" I communicate in {languages or 'English'}.",
        "",
        "I understand that this role may involve working with production teams, third-party IT specialists, and safety-critical environments. "
        "I am comfortable asking for help early, documenting what changed, and escalating when a problem is outside my scope.",
        "",
        "I would welcome the chance to discuss how my background fits your team. Thank you for your time and consideration.",
        "",
        "Sincerely,",
        _value(profile, "name"),
        _value(profile, "email", ""),
        _value(profile, "phone", ""),
        _value(profile, "linkedin", ""),
        "",
        "---",
        "[DRAFT ONLY. Verify every claim, date, contact detail and legal declaration before submitting.]",
    ]
    return "\n".join(lines)


def application_email(profile: dict[str, Any], job: dict[str, Any]) -> str:
    title = str(job.get("title", "the role"))
    company = str(job.get("company", "your company")) or "your company"
    reference = str(job.get("url", "")).strip()
    lines = [
        f"Subject: Application for {title} - {_value(profile, 'name')}",
        "",
        f"Dear Hiring Team at {company},",
        "",
        f"Please find attached my application for the {title} position"
        + (f" (reference: {reference})" if reference else "")
        + ".",
        "",
        "I have included my CV and the supporting documents requested in the posting. I am available for an interview online and can discuss relocation or permit requirements if I am shortlisted.",
        "",
        "Thank you for reviewing my application.",
        "",
        "Best regards,",
        _value(profile, "name"),
        _value(profile, "phone", ""),
        _value(profile, "email", ""),
        "",
        "---",
        "[DRAFT ONLY. Confirm the recipient address and attachments before sending.]",
    ]
    return "\n".join(lines)


def _slug(value: str, fallback: str = "job") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return cleaned[:60] or fallback


def packet_checklist(job: dict[str, Any], analysis: dict[str, Any] | None = None) -> str:
    analysis = analysis or {}
    flags = analysis.get("red_flags", [])
    lines = [
        "# Application packet checklist",
        "",
        "This packet is prepared for human review. The agent does not create accounts, solve CAPTCHAs, or submit applications.",
        "",
        "## Job",
        f"- Title: {job.get('title', '')}",
        f"- Company: {job.get('company', '')}",
        f"- Location: {job.get('location', '')}",
        f"- URL: {job.get('url', '') or '[none]'}",
        f"- Match score: {analysis.get('score', 'not scored')}",
        f"- Recommendation: {analysis.get('recommendation', 'not scored')}",
        "",
        "## Before you submit",
        "- [ ] Confirm the employer's real domain and the recruiter's identity.",
        "- [ ] Confirm that the role offers visa/permit sponsorship and meets the applicable salary threshold.",
        "- [ ] Confirm the work location and whether relocation is required.",
        "- [ ] Use one canonical phone number and email address everywhere.",
        "- [ ] Attach the correct CV version, degree/provisional certificate, transcripts and certificates.",
        "- [ ] Read every declaration and never sign an untrue statement.",
        "- [ ] Never pay a deposit, 'processing fee' or 'visa fee' to an employer or agent.",
        "- [ ] Submit manually and save the confirmation email or reference number.",
        "",
        "## Red flags found",
    ]
    if flags:
        for flag in flags:
            lines.append(f"- **{flag.get('label')}** ({flag.get('severity')}): {flag.get('why')}")
    else:
        lines.append("- None detected by the local rules. This is not a guarantee.")
    lines.extend(
        [
            "",
            "## Attachments",
            "- [ ] CV (PDF)",
            "- [ ] Cover letter (PDF, after review)",
            "- [ ] Degree certificate or provisional certificate",
            "- [ ] Transcripts / grade cards",
            "- [ ] Relevant certificates",
            "- [ ] Passport page (only if the verified portal requires it)",
            "",
            "## Log after submitting",
            "- Date:",
            "- Portal / email:",
            "- Confirmation number:",
            "- Follow-up date:",
        ]
    )
    return "\n".join(lines) + "\n"


def create_packet(
    conn: sqlite3.Connection,
    *,
    job_id: int,
    profile: dict[str, Any],
    out_root: Path | str,
    analysis: dict[str, Any] | None = None,
) -> Path:
    row = get_job(conn, job_id)
    if row is None:
        raise ValueError(f"Job {job_id} not found")
    job = dict(row)
    packet_dir = Path(out_root) / f"{job_id:04d}-{_slug(str(job.get('company') or job.get('title') or 'job'))}"
    packet_dir.mkdir(parents=True, exist_ok=True)

    (packet_dir / "cover-letter.md").write_text(cover_letter(profile, job, analysis), encoding="utf-8")
    (packet_dir / "email.txt").write_text(application_email(profile, job), encoding="utf-8")
    (packet_dir / "job-description.md").write_text(
        f"# {job.get('title', '')}\n\n**Company:** {job.get('company', '')}\n\n"
        f"**Location:** {job.get('location', '')}\n\n**URL:** {job.get('url', '')}\n\n---\n\n"
        f"{job.get('description', '')}\n",
        encoding="utf-8",
    )
    (packet_dir / "checklist.md").write_text(packet_checklist(job, analysis), encoding="utf-8")
    (packet_dir / "analysis.json").write_text(
        json.dumps(analysis or {}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (packet_dir / "DO-NOT-AUTOSUBMIT.txt").write_text(
        "This packet is a draft. Review it and submit it yourself through the official portal.\n",
        encoding="utf-8",
    )

    conn.execute(
        "INSERT INTO applications (job_id, status, packet_dir, created_at) VALUES (?, 'prepared', ?, ?)",
        (job_id, str(packet_dir), utc_now()),
    )
    conn.commit()
    return packet_dir
