"""Unit tests for LaTeX (.tex) CV detection and ATS plain-text extraction."""

from app.services.ats_precheck import run_ats_precheck
from app.services.cv_parser import extract_cv_upload, extract_latex_text, is_latex_content

SAMPLE_LATEX_CV = r"""
% Personal Resume Template - should not appear in extracted text
\documentclass[letterpaper,11pt]{article}
\usepackage[empty]{fullpage}
\usepackage{hyperref}

\begin{document}

\begin{center}
  \textbf{\Huge \scshape Jane Doe} \\ \vspace{1pt}
  jane.doe@example.com $|$ +1-555-0100 $|$ \href{https://linkedin.com/in/janedoe}{LinkedIn}
\end{center}

\section{Summary}
Senior Backend Engineer with 7 years building Python, FastAPI, and PostgreSQL platforms.

\section{Experience}
\resumeSubHeadingListStart
  \resumeSubheading
    {Senior Backend Engineer}{2022 -- Present}
    {Acme Cloud}{Remote}
    \resumeItemListStart
      \resumeItem{Reduced API p95 latency by 42\% using PostgreSQL partial indexes and FastAPI.}
      \resumeItem{Scaled Docker microservices to handle 3x daily traffic without downtime.}
    \resumeItemListEnd
\resumeSubHeadingListEnd

\section{Skills}
\textbf{Languages \& Tools:} Python, FastAPI, PostgreSQL, Docker, SQLAlchemy

\section{Education}
B.S. in Computer Science

\end{document}
"""


def test_detects_latex_and_extracts_clean_ats_text():
    assert is_latex_content(SAMPLE_LATEX_CV) is True
    assert is_latex_content("Plain text CV without any latex commands") is False

    plain = extract_latex_text(SAMPLE_LATEX_CV)
    assert "Personal Resume Template" not in plain  # comment stripped
    assert r"\documentclass" not in plain
    assert "Jane Doe" in plain
    assert "42%" in plain  # escaped \% preserved cleanly
    assert "LinkedIn (https://linkedin.com/in/janedoe)" in plain
    assert "- Reduced API p95 latency by 42%" in plain

    ats = run_ats_precheck(
        plain,
        "Looking for Senior Backend Engineer with Python, FastAPI, PostgreSQL, and Docker.",
        required_skills=["Python", "FastAPI", "PostgreSQL"],
    )
    assert ats["has_email"] is True
    assert "experience" in ats["detected_sections"]
    assert "skills" in ats["detected_sections"]
    assert "education" in ats["detected_sections"]
    assert ats["quantified_metrics_count"] >= 2
    assert "python" in ats["deterministic_matched_terms"]


def test_extract_cv_upload_preserves_tex_source():
    extracted = extract_cv_upload("jane_resume.tex", SAMPLE_LATEX_CV.encode("utf-8"))
    assert extracted.cv_format == "latex"
    assert extracted.raw_source == SAMPLE_LATEX_CV
    assert "42%" in extracted.plain_text
