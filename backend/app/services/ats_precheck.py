"""Deterministic ATS pre-check: structure, metrics, formatting risks & keyword overlap."""

from __future__ import annotations

from collections import Counter
import re

SECTION_PATTERNS: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "profile", "objective", "about"),
    "experience": ("experience", "employment", "work history", "career"),
    "skills": ("skills", "technologies", "tech stack", "competencies", "tools"),
    "education": ("education", "academic", "certifications", "degrees"),
    "projects": ("projects", "open source", "publications"),
}

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "its", "of", "on", "or", "our", "that", "the", "their", "this",
    "to", "we", "will", "with", "you", "your", "work", "team", "role", "ability",
    "experience", "years", "using", "build", "building", "strong", "skills", "good",
    "preferred", "required", "plus", "including", "such", "well", "who", "what",
    "looking", "join", "help", "company", "engineering", "product", "software",
}


def _extract_tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z][a-zA-Z0-9+#./-]{1,30}", text.lower())


def _detect_sections(cv_text: str) -> list[str]:
    lower = cv_text.lower()
    detected: list[str] = []
    for section_name, keywords in SECTION_PATTERNS.items():
        for kw in keywords:
            if re.search(rf"(?:^|\n)\s*[#*\-]*\s*{re.escape(kw)}\b", lower):
                detected.append(section_name)
                break
    return detected


def _extract_jd_terms(jd_text: str, required_skills: list[str], top_k: int = 25) -> list[str]:
    seen: list[str] = []
    for skill in required_skills:
        s = skill.strip().lower()
        if s and s not in seen:
            seen.append(s)

    counts = Counter(
        tok.strip(".,:/()")
        for tok in _extract_tokens(jd_text)
        if len(tok.strip(".,:/()")) >= 2
    )
    for token, _freq in counts.most_common(60):
        if token in STOPWORDS or token.isdigit() or len(token) < 2:
            continue
        if token not in seen:
            seen.append(token)
        if len(seen) >= top_k:
            break
    return seen


def run_ats_precheck(
    cv_text: str,
    job_description: str,
    required_skills: list[str] | None = None,
) -> dict:
    """Compute deterministic ATS readiness and keyword overlap metrics before calling Gemini."""
    required_skills = required_skills or []
    words = cv_text.split()
    word_count = len(words)
    lines = [ln.strip() for ln in cv_text.splitlines() if ln.strip()]
    bullet_count = sum(1 for ln in lines if ln.startswith(("-", "*", "•", "▪")))
    quantified_matches = re.findall(r"\b\d+(?:\.\d+)?%|\$\d+[kKmMbB+]?|\b\d+[xX]\b|\b\d{2,}\+", cv_text)
    quantified_count = len(quantified_matches)

    has_email = bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cv_text))
    has_phone_or_link = bool(
        re.search(r"(\+?\d[\d\s\-()]{7,}\d|linkedin\.com|github\.com|https?://)", cv_text, re.I)
    )
    detected_sections = _detect_sections(cv_text)

    warnings: list[str] = []
    if not has_email:
        warnings.append("No email address detected in CV text.")
    if not has_phone_or_link:
        warnings.append("No phone number or portfolio/LinkedIn link detected.")
    for core_sec in ("experience", "skills", "education"):
        if core_sec not in detected_sections:
            warnings.append(f"Standard ATS section heading '{core_sec.title()}' not clearly detected.")
    if word_count < 180:
        warnings.append(f"CV appears short ({word_count} words); ATS parsers may find insufficient detail.")
    elif word_count > 1600:
        warnings.append(f"CV is lengthy ({word_count} words); consider tightening to <= 2 pages.")
    if quantified_count < 2:
        warnings.append("Few quantified impact metrics (%, $, multipliers) detected.")

    jd_terms = _extract_jd_terms(job_description, required_skills)
    cv_lower = cv_text.lower()
    cv_tokens = set(_extract_tokens(cv_text))
    matched_terms: list[str] = []
    missing_terms: list[str] = []
    for term in jd_terms:
        if " " in term or "." in term or "+" in term or "#" in term:
            present = term in cv_lower
        else:
            present = term in cv_tokens or term in cv_lower
        if present:
            matched_terms.append(term)
        else:
            missing_terms.append(term)

    overlap_ratio = round(len(matched_terms) / len(jd_terms), 3) if jd_terms else 0.0

    return {
        "word_count": word_count,
        "bullet_count": bullet_count,
        "quantified_metrics_count": quantified_count,
        "has_email": has_email,
        "has_phone_or_link": has_phone_or_link,
        "detected_sections": detected_sections,
        "warnings": warnings,
        "jd_terms_checked": jd_terms,
        "deterministic_matched_terms": matched_terms,
        "deterministic_missing_terms": missing_terms,
        "keyword_overlap_ratio": overlap_ratio,
    }
