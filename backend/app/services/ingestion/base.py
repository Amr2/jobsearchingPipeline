"""Shared NormalizedJob structure and HTML cleanup utilities."""

from dataclasses import dataclass
from datetime import datetime, timezone
import html
import re

from bs4 import BeautifulSoup


@dataclass
class NormalizedJob:
    source: str
    url: str
    title: str
    company: str
    description_text: str
    external_id: str | None = None
    location: str | None = None
    is_remote: bool = False
    salary_text: str | None = None
    posted_at: datetime | None = None
    raw_payload: dict | None = None
    is_manual: bool = False


def html_to_text(raw_html: str | None) -> str:
    """Decode HTML entities and extract clean readable text."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    soup = BeautifulSoup(unescaped, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def parse_datetime_safe(value: str | int | float | None) -> datetime | None:
    """Parse ISO8601 strings or Unix timestamps (seconds or ms) safely."""
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)):
            ts = value / 1000.0 if value > 1e11 else float(value)
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        raw = str(value).strip()
        if raw.isdigit():
            num = int(raw)
            ts = num / 1000.0 if num > 1e11 else float(num)
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def infer_is_remote(location: str | None, title: str | None = None, description: str | None = None) -> bool:
    """Heuristic check for remote positions when API does not expose a boolean flag."""
    text = f"{location or ''} {title or ''}".lower()
    if any(tok in text for tok in ("remote", "anywhere", "work from home", "distributed")):
        return True
    if description and re.search(r"\b100%\s*remote\b|\bfully\s*remote\b", description, re.I):
        return True
    return False
