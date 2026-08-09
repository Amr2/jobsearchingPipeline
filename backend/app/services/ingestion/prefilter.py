"""Strict deterministic CV + Desired-Job relevance matching and pre-filtering."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from app.services.ats_precheck import STOPWORDS

GENERIC_TITLE_STOPWORDS: set[str] = {
    "senior", "sr", "junior", "jr", "mid", "middle", "staff", "principal", "lead",
    "head", "chief", "vp", "director", "manager", "engineer", "developer", "programmer",
    "architect", "specialist", "analyst", "consultant", "coordinator", "associate",
    "intern", "internship", "graduate", "entry", "level", "ii", "iii", "iv", "remote",
    "hybrid", "onsite", "full", "time", "part", "contract", "the", "and", "or", "for",
    "of", "in", "at", "with", "to", "a", "an",
}

ROLE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "backend": ("back-end", "back end", "server-side", "api", "microservices"),
    "back-end": ("backend", "server-side", "api"),
    "frontend": ("front-end", "front end", "ui", "client-side"),
    "front-end": ("frontend", "ui", "client-side"),
    "fullstack": ("full-stack", "full stack"),
    "full-stack": ("fullstack", "full stack"),
    "software": ("swe", "sde", "application", "systems"),
    "ml": ("machine learning", "deep learning", "nlp"),
    "ai": ("artificial intelligence", "llm", "genai", "generative ai", "agentic"),
    "devops": ("sre", "site reliability", "platform", "infrastructure", "ci/cd"),
    "sre": ("site reliability", "devops", "infrastructure", "platform"),
    "platform": ("infrastructure", "devops", "sre"),
    "data": ("analytics", "etl", "data pipeline", "warehouse", "spark"),
    "mobile": ("ios", "android", "flutter", "react native", "swift", "kotlin"),
    "qa": ("quality assurance", "sdet", "test automation"),
    "security": ("appsec", "infosec", "cybersecurity", "secops"),
    "cloud": ("aws", "gcp", "azure", "kubernetes"),
}

UNRELATED_DEPARTMENT_TERMS: tuple[str, ...] = (
    "nurse", "registered nurse", "physician", "doctor", "dentist", "pharmacist",
    "therapist", "accountant", "bookkeeper", "auditor", "tax manager", "recruiter",
    "talent acquisition", "human resources", "hr manager", "people partner",
    "account executive", "sales representative", "business development representative",
    "sdr", "bdr", "customer support", "customer service", "help desk",
    "truck driver", "delivery driver", "warehouse", "forklift", "electrician",
    "plumber", "hvac", "civil engineer", "mechanical engineer", "structural engineer",
    "chemical engineer", "paralegal", "attorney", "teacher", "chef", "cashier",
    "retail store", "call center",
)

SKILL_LEXICON: tuple[str, ...] = (
    "python", "fastapi", "django", "flask", "sqlalchemy", "pydantic", "asyncio",
    "postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis", "elasticsearch",
    "kafka", "rabbitmq", "celery", "graphql", "rest", "grpc", "microservices",
    "docker", "kubernetes", "k8s", "terraform", "ansible", "helm", "linux",
    "aws", "gcp", "azure", "cloudflare", "nginx", "ci/cd", "github actions",
    "typescript", "javascript", "react", "next.js", "nextjs", "vue", "angular",
    "node.js", "nodejs", "express", "nestjs", "html", "css", "tailwind", "vite",
    "go", "golang", "rust", "java", "spring", "spring boot", "kotlin", "swift",
    "c#", ".net", "asp.net", "c++", "php", "laravel", "ruby", "rails", "scala",
    "spark", "airflow", "dbt", "snowflake", "bigquery", "databricks", "hadoop",
    "pandas", "numpy", "scikit-learn", "pytorch", "tensorflow", "langchain",
    "llm", "rag", "openai", "gemini", "claude", "machine learning", "deep learning",
    "nlp", "computer vision", "mlops", "terraform", "prometheus", "grafana",
    "datadog", "git", "agile", "scrum", "playwright", "pytest", "jest", "cypress",
    "figma", "product management", "sql",
)


@dataclass
class PrefilterMatch:
    """Matched job with deterministic CV + Desired-Job relevance breakdown."""

    job: Any
    relevance_score: float
    matched_role_terms: list[str] = field(default_factory=list)
    matched_required_skills: list[str] = field(default_factory=list)
    matched_cv_skills: list[str] = field(default_factory=list)


def term_in_text(text: str, term: str) -> bool:
    """Word/token-boundary match supporting punctuation symbols like C++, C#, .NET, Node.js."""
    clean = term.strip().lower()
    if not clean or len(clean) < 2 and clean not in ("c", "r"):
        return False
    pattern = r"(?<![a-z0-9+#])" + re.escape(clean) + r"(?![a-z0-9+#])"
    return bool(re.search(pattern, text.lower()))


def extract_cv_signals(candidate: Any | None) -> tuple[list[str], list[str]]:
    """Extract deterministic technical skills and role keywords from CandidateProfile."""
    if candidate is None:
        return [], []

    skills: list[str] = []
    seen_skills: set[str] = set()

    def _add_skill(s: str) -> None:
        clean = s.strip()
        low = clean.lower()
        if clean and low not in seen_skills and low not in STOPWORDS:
            seen_skills.add(low)
            skills.append(clean)

    parsed = getattr(candidate, "parsed_cv_json", None) or {}
    if isinstance(parsed, dict):
        for sk in parsed.get("skills") or []:
            if isinstance(sk, str):
                _add_skill(sk)

    raw_cv = (getattr(candidate, "raw_cv_text", None) or "").strip()
    if raw_cv:
        for lex in SKILL_LEXICON:
            if term_in_text(raw_cv, lex):
                _add_skill(lex)

    role_tokens: list[str] = []
    seen_roles: set[str] = set()
    role_sources: list[str] = []
    if isinstance(parsed, dict):
        if parsed.get("headline"):
            role_sources.append(str(parsed["headline"]))
        for r in parsed.get("roles") or []:
            if isinstance(r, dict) and r.get("title"):
                role_sources.append(str(r["title"]))
    if raw_cv:
        role_sources.extend(raw_cv.splitlines()[:12])

    for src in role_sources:
        for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9+#/-]{1,25}", src.lower()):
            if tok not in GENERIC_TITLE_STOPWORDS and tok not in STOPWORDS and tok not in seen_roles:
                seen_roles.add(tok)
                role_tokens.append(tok)

    return skills[:40], role_tokens[:12]


def _discriminating_tokens(phrases: list[str]) -> list[str]:
    tokens: list[str] = []
    seen: set[str] = set()
    for phrase in phrases:
        for tok in re.findall(r"[a-zA-Z0-9+#/-]+", phrase.lower()):
            if len(tok) < 2 or tok in GENERIC_TITLE_STOPWORDS:
                continue
            if tok not in seen:
                seen.add(tok)
                tokens.append(tok)
    return tokens


def _matches_location(job: Any, locations: list[str], remote_pref: str) -> bool:
    loc_lower = (getattr(job, "location", None) or "").lower()
    is_remote = bool(getattr(job, "is_remote", False))
    combined = f"{getattr(job, 'title', '')} {loc_lower} {getattr(job, 'description_text', '')[:500]}".lower()

    if remote_pref == "remote":
        if not is_remote and "remote" not in loc_lower and "anywhere" not in loc_lower:
            return False

    if locations:
        if is_remote and remote_pref in ("any", "remote") and any(
            w in loc_lower for w in ("worldwide", "anywhere", "global", "remote")
        ):
            return True
        if not any(term_in_text(loc_lower, loc) or term_in_text(combined, loc) for loc in locations):
            return False

    return True


def _is_unrelated_department(title_lower: str, allowed_context: str) -> bool:
    for bad in UNRELATED_DEPARTMENT_TERMS:
        if term_in_text(title_lower, bad) and not term_in_text(allowed_context, bad):
            return True
    return False


def _evaluate_match(
    job: Any,
    sp: Any,
    *,
    cv_skills: list[str],
    cv_role_tokens: list[str],
    extra_keywords: list[str],
    strictness: str,
    allowed_context: str,
) -> PrefilterMatch | None:
    title_lower = (getattr(job, "title", "") or "").lower()
    desc_lower = (getattr(job, "description_text", "") or "").lower()
    combined = f"{title_lower}\n{getattr(job, 'company', '')}\n{getattr(job, 'location', '') or ''}\n{desc_lower}".lower()

    if _is_unrelated_department(title_lower, allowed_context):
        return None

    target_roles = [r.strip() for r in (getattr(sp, "target_roles", None) or []) if r and r.strip()]
    req_skills = [s.strip() for s in (getattr(sp, "required_skills", None) or []) if s and s.strip()] + [
        k.strip() for k in extra_keywords if k and k.strip()
    ]
    pref_skills = [s.strip() for s in (getattr(sp, "preferred_skills", None) or []) if s and s.strip()]

    # 1. Role matching (title exact phrases + discriminating role tokens & synonyms)
    title_exact_hits: list[str] = []
    matched_role_terms: list[str] = []
    for role in target_roles:
        if term_in_text(title_lower, role):
            title_exact_hits.append(role)
            matched_role_terms.append(role)

    role_tokens = _discriminating_tokens(target_roles)
    title_token_hits: list[str] = []
    body_role_hits: list[str] = []
    for tok in role_tokens:
        variants = (tok, *ROLE_SYNONYMS.get(tok, ()))
        if any(term_in_text(title_lower, v) for v in variants):
            title_token_hits.append(tok)
            if tok not in matched_role_terms:
                matched_role_terms.append(tok)
        elif any(term_in_text(combined, v) for v in variants):
            body_role_hits.append(tok)

    # Secondary CV role tokens if user gave very sparse target_roles
    cv_title_hits = [
        tok for tok in cv_role_tokens[:6]
        if term_in_text(title_lower, tok) and tok not in matched_role_terms
    ]

    # 2. Skill matching (required, preferred, and candidate CV skills)
    matched_req = [sk for sk in req_skills if term_in_text(combined, sk)]
    matched_pref = [sk for sk in pref_skills if term_in_text(combined, sk)]
    matched_cv = [sk for sk in cv_skills if term_in_text(combined, sk)]

    # Enforce role alignment when target_roles are specified
    if target_roles:
        role_ok = bool(title_exact_hits) or len(title_token_hits) >= 1 or (
            len(body_role_hits) >= 1 and len(matched_req) >= 2
        )
        if not role_ok:
            return None
    elif cv_role_tokens:
        # No target_roles set: require at least CV role or 2 CV skill hits
        if not cv_title_hits and len(matched_cv) < 2:
            return None

    # Enforce strict or balanced skill + CV gates
    if strictness == "strict":
        if req_skills:
            min_req_needed = min(3, max(1, (len(req_skills) + 1) // 2))
            if not (
                len(matched_req) >= min_req_needed
                or (len(matched_req) >= 1 and bool(title_exact_hits))
            ):
                return None
        if cv_skills:
            min_cv_needed = 1 if req_skills else min(2, len(cv_skills))
            if len(matched_cv) < min_cv_needed:
                return None
    else:
        # Balanced mode
        if req_skills and len(matched_req) < 1:
            return None
        if not (title_exact_hits or title_token_hits or len(matched_cv) >= 2):
            return None

    # Compute normalized 0-100 deterministic relevance score
    role_pts = 40.0 if title_exact_hits else min(35.0, len(title_token_hits) * 20.0 + len(cv_title_hits) * 10.0)
    req_ratio = (len(matched_req) / len(req_skills)) if req_skills else 0.7
    cv_ratio = min(1.0, len(matched_cv) / max(1, min(6, len(cv_skills)))) if cv_skills else 0.6
    pref_pts = min(10.0, len(matched_pref) * 3.5)
    score = round(min(100.0, role_pts + req_ratio * 30.0 + cv_ratio * 20.0 + pref_pts), 1)

    return PrefilterMatch(
        job=job,
        relevance_score=score,
        matched_role_terms=matched_role_terms or cv_title_hits,
        matched_required_skills=matched_req,
        matched_cv_skills=matched_cv,
    )


def prefilter_jobs(
    jobs: list[Any],
    search_profile: Any,
    *,
    candidate: Any | None = None,
    extra_keywords: list[str] | None = None,
    max_jobs_override: int | None = None,
) -> tuple[list[PrefilterMatch], int]:
    """Strictly match jobs against BOTH candidate CV and Desired Job preferences.

    Manual jobs (`job.is_manual == True`) always pass so users can test ATS ratings
    against any specific posting they paste or supply by URL.
    Returns `(selected_matches, filtered_out_count)`.
    """
    extra_keywords = extra_keywords or []
    sources_cfg = getattr(search_profile, "sources_config", None) or {}
    strictness = str(sources_cfg.get("match_strictness") or "strict").lower()
    limit = max_jobs_override or getattr(search_profile, "max_jobs_to_evaluate", 10) or 10

    excluded = [kw.strip().lower() for kw in (getattr(search_profile, "excluded_keywords", None) or []) if kw.strip()]
    locations = [loc.strip().lower() for loc in (getattr(search_profile, "locations", None) or []) if loc.strip()]
    remote_pref = (getattr(search_profile, "remote_preference", None) or "any").lower()

    cv_skills, cv_role_tokens = extract_cv_signals(candidate)
    allowed_context = " ".join(
        list(getattr(search_profile, "target_roles", None) or [])
        + [getattr(candidate, "raw_cv_text", "") or ""]
    ).lower()

    kept_manual: list[PrefilterMatch] = []
    candidates: list[PrefilterMatch] = []
    filtered_out = 0

    for job in jobs:
        if getattr(job, "is_manual", False):
            kept_manual.append(
                PrefilterMatch(
                    job=job,
                    relevance_score=100.0,
                    matched_role_terms=["manual"],
                    matched_required_skills=[],
                    matched_cv_skills=[],
                )
            )
            continue

        combined = f"{getattr(job, 'title', '')} {getattr(job, 'company', '')} {getattr(job, 'location', '') or ''} {getattr(job, 'description_text', '')}".lower()
        if any(term_in_text(combined, ex) for ex in excluded):
            filtered_out += 1
            continue

        if not _matches_location(job, locations, remote_pref):
            filtered_out += 1
            continue

        match = _evaluate_match(
            job,
            search_profile,
            cv_skills=cv_skills,
            cv_role_tokens=cv_role_tokens,
            extra_keywords=extra_keywords,
            strictness=strictness,
            allowed_context=allowed_context,
        )
        if match is None:
            filtered_out += 1
            continue
        candidates.append(match)

    candidates.sort(key=lambda m: m.relevance_score, reverse=True)
    selected = kept_manual + candidates[:limit]

    seen_ids: set[int] = set()
    unique: list[PrefilterMatch] = []
    for item in selected:
        jid = getattr(item.job, "id", id(item.job))
        if jid not in seen_ids:
            seen_ids.add(jid)
            unique.append(item)
    return unique, filtered_out
