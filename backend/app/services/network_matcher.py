"""LinkedIn Connections.csv parser and normalized company name matching."""

from __future__ import annotations

import csv
from io import StringIO
import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Job, NetworkContact

COMPANY_SUFFIXES = (
    "incorporated",
    "inc",
    "llc",
    "ltd",
    "limited",
    "corp",
    "corporation",
    "co",
    "company",
    "gmbh",
    "plc",
    "ag",
    "sa",
    "bv",
    "pty",
)


def normalize_company_name(name: str | None) -> str:
    """Normalize a company name for deterministic cross-referencing."""
    if not name:
        return ""
    cleaned = name.lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    tokens = [tok for tok in cleaned.split() if tok and tok not in COMPANY_SUFFIXES]
    return " ".join(tokens).strip()


def parse_linkedin_connections_csv(csv_text: str) -> list[dict[str, str]]:
    """Parse LinkedIn's Connections.csv, skipping any preamble lines before header."""
    lines = csv_text.lstrip("\ufeff").splitlines()
    header_idx = None
    for idx, line in enumerate(lines[:15]):
        lower = line.lower()
        if "first name" in lower and "last name" in lower and "company" in lower:
            header_idx = idx
            break
    if header_idx is None:
        raise ValueError(
            "Could not find LinkedIn CSV header row ('First Name', 'Last Name', 'Company')."
        )

    csv_body = "\n".join(lines[header_idx:])
    reader = csv.DictReader(StringIO(csv_body))
    rows: list[dict[str, str]] = []
    for raw in reader:
        # Normalize keys to lowercase stripped
        norm = {str(k).strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        company = norm.get("company", "")
        first_name = norm.get("first name", "")
        last_name = norm.get("last name", "")
        if not company or not (first_name or last_name):
            continue
        rows.append(
            {
                "first_name": first_name,
                "last_name": last_name,
                "company": company,
                "company_normalized": normalize_company_name(company),
                "position": norm.get("position", ""),
                "email": norm.get("email address", ""),
                "profile_url": norm.get("url", ""),
                "connected_on": norm.get("connected on", ""),
            }
        )
    return rows


def replace_candidate_contacts(
    db: Session,
    candidate_profile_id: int,
    contacts_data: list[dict[str, str]],
) -> int:
    """Replace saved LinkedIn contacts for a candidate and return count inserted."""
    db.execute(
        delete(NetworkContact).where(NetworkContact.candidate_profile_id == candidate_profile_id)
    )
    objects = [
        NetworkContact(
            candidate_profile_id=candidate_profile_id,
            first_name=item["first_name"][:120],
            last_name=item["last_name"][:120],
            company=item["company"][:255],
            company_normalized=item["company_normalized"][:255],
            position=item["position"][:255] or None,
            email=item["email"][:255] or None,
            profile_url=item["profile_url"][:500] or None,
            connected_on=item["connected_on"][:64] or None,
        )
        for item in contacts_data
    ]
    if objects:
        db.add_all(objects)
    db.commit()
    return len(objects)


def find_contacts_for_company(
    db: Session,
    candidate_profile_id: int,
    company_name: str,
) -> list[NetworkContact]:
    """Return all saved LinkedIn contacts matching the given company name."""
    norm = normalize_company_name(company_name)
    if not norm:
        return []
    contacts = db.scalars(
        select(NetworkContact).where(NetworkContact.candidate_profile_id == candidate_profile_id)
    ).all()
    matched: list[NetworkContact] = []
    for contact in contacts:
        cn = contact.company_normalized
        if not cn:
            continue
        if cn == norm or (len(cn) >= 4 and len(norm) >= 4 and (cn in norm or norm in cn)):
            matched.append(contact)
    return matched


def build_company_contact_map(db: Session, candidate_profile_id: int) -> dict[str, list[NetworkContact]]:
    """Preload contacts grouped by normalized company for fast batch lookup."""
    contacts = db.scalars(
        select(NetworkContact).where(NetworkContact.candidate_profile_id == candidate_profile_id)
    ).all()
    grouped: dict[str, list[NetworkContact]] = {}
    for c in contacts:
        if c.company_normalized:
            grouped.setdefault(c.company_normalized, []).append(c)
    return grouped


def count_warm_contacts_for_job(
    job: Job,
    contact_map: dict[str, list[NetworkContact]],
) -> list[NetworkContact]:
    """Match a job against a preloaded normalized company contact map."""
    target = job.company_normalized or normalize_company_name(job.company)
    if not target:
        return []
    if target in contact_map:
        return contact_map[target]
    matches: list[NetworkContact] = []
    if len(target) >= 4:
        for comp_norm, items in contact_map.items():
            if len(comp_norm) >= 4 and (comp_norm in target or target in comp_norm):
                matches.extend(items)
    return matches
