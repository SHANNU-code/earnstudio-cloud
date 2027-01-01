from __future__ import annotations

from datetime import date
from typing import Any


COUNTRY_LINKS = {
    "FI": {
        "name": "Finland",
        "work": "https://migri.fi/en/residence-permit-for-a-specialist",
        "jobs": "https://tyomarkkinatori.fi/en",
        "relocation": "https://www.workinfinland.com/",
        "study": "https://studyinfo.fi/",
    },
    "NL": {
        "name": "Netherlands",
        "work": "https://ind.nl/en/residence-permits/work/highly-skilled-migrant",
        "jobs": "https://www.werk.nl/",
        "relocation": "https://www.iamexpat.nl/",
        "study": "https://studyinnl.org/",
    },
}


def _days_until(target: str) -> int:
    try:
        target_date = date.fromisoformat(target)
    except ValueError:
        return 0
    return (target_date - date.today()).days


def relocation_plan(country: str = "FI", arrival: str = "2027-03-01", profile: dict[str, Any] | None = None) -> str:
    country = country.upper()
    info = COUNTRY_LINKS.get(country, COUNTRY_LINKS["FI"])
    days = _days_until(arrival)
    profile = profile or {}
    relocation = profile.get("relocation", {})
    documents = profile.get("documents", {})

    lines = [
        f"# Relocation plan: {info['name']}",
        "",
        f"Target arrival: **{arrival}** ({days} days from today).",
        "",
        "## Reality check",
        "- A March arrival is only realistic with a signed job offer (or another residence basis) and an approved residence permit.",
        "- Student intakes are usually August/September, not March. Check Studyinfo.fi / Study in NL for exact dates.",
        "- Do not book flights before the residence permit is decided and you have verified the start date in writing.",
        "- No agent can guarantee an income of INR 5-10 lakh in six months. The app can track the goal and help you execute, but the result depends on sales, clients, costs, taxes and effort.",
        "",
        "## Gate 1: identity and documents",
        "- [ ] Passport valid for at least the planned trip and permit period.",
        "- [ ] Final degree certificate or provisional certificate (your supplementary exam and degree status must be resolved).",
        "- [ ] Consolidated transcripts and grade cards.",
        "- [ ] English test score if a university, employer or permit asks for one.",
        "- [ ] One canonical CV, one canonical phone number and one canonical email address.",
        "- [ ] Certificate bundle: only real certificates, with exact names and dates.",
        f"- [ ] Current CV path: {documents.get('cv') or '[not set]'}",
        "",
        "## Gate 2: legal route and job offer",
        f"- [ ] Read the official work route: {info['work']}",
        f"- [ ] Search official jobs: {info['jobs']}",
        f"- [ ] Confirm in writing: employer can sponsor, salary meets the threshold, location and start date.",
        "- [ ] Check whether the employer is a recognised sponsor / has a permit process.",
        "- [ ] Keep a copy of the offer, contract and job posting.",
        "- [ ] Finland specialist permit (2026): the official Migri salary threshold is EUR 3,937/month; the fast track can decide in about two weeks. Verify the 2027 amount.",
        "- [ ] Netherlands highly-skilled migrant (2026): the IND thresholds are available at ind.nl; the employer normally must be a recognised sponsor. Verify the 2027 amounts.",
        "",
        "## Gate 3: residence permit",
        "- [ ] Apply on the official portal (Enter Finland for Finland; IND for the Netherlands).",
        "- [ ] Pay only official government fees, never a recruiter 'visa fee'.",
        "- [ ] Book biometrics / VFS appointment and keep the receipt.",
        "- [ ] Arrange insurance, proof of funds if required, and accommodation.",
        "- [ ] Monitor the decision; do not travel on a pending permit unless the official rules allow it.",
        "",
        "## Gate 4: travel and first month",
        "- [ ] Book a refundable flight only after the permit decision.",
        "- [ ] Keep EUR 1,500-2,500 as an arrival buffer if possible.",
        "- [ ] Arrange a SIM, bank appointment, tax registration, and local registration.",
        "- [ ] Save the embassy/consulate contact and emergency numbers.",
        "- [ ] Keep a scanned document backup in encrypted storage.",
        "",
        "## Two tracks (two apples)",
        "1. **Career track:** job pipeline -> tailored packet -> human review -> interview -> permit.",
        "2. **Cash track:** online store / freelance ledger -> monthly profit -> target progress.",
        "",
        "Use `jobcopilot dashboard` to see both tracks together, and `jobcopilot money summary` for the cash ledger.",
        "",
        "## Weekly operating rhythm",
        "- Monday: review dashboard, choose 3 high-fit jobs, review cash entries.",
        "- Tuesday-Wednesday: prepare 2 application packets and 1 interview-practice block.",
        "- Thursday: work on the online store / client offer, not just admin.",
        "- Friday: follow up, update ledger, back up `data/`, review what failed.",
        "- Weekend: rest, study the target country language, and do one long interview/presentation practice.",
        "",
        "## Official links",
        f"- Work permit: {info['work']}",
        f"- Jobs: {info['jobs']}",
        f"- Relocation: {info['relocation']}",
        f"- Study: {info['study']}",
        "",
        "## Personal facts to confirm before using this plan",
        f"- Nationality set: {'yes' if profile.get('nationality') else 'no'}",
        f"- Visa sponsorship needed: {relocation.get('needs_visa_sponsorship', True)}",
        f"- Target month in profile: {relocation.get('target_month', 'not set')}",
        "",
        "This is an organisational checklist, not legal or financial advice. Verify rules with the official authorities.",
    ]
    return "\n".join(lines) + "\n"
