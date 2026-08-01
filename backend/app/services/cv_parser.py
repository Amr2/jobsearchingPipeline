"""CV text extraction for PDF, DOCX, LaTeX (.tex), Markdown, and plain text uploads."""

from dataclasses import dataclass
from io import BytesIO
import re

from docx import Document
from pypdf import PdfReader


class CVExtractionError(ValueError):
    """Raised when an uploaded CV file cannot be parsed or is empty."""


@dataclass
class ExtractedCV:
    """Normalized plain text paired with detected format and optional original source."""

    plain_text: str
    cv_format: str
    raw_source: str | None = None


LATEX_MARKERS = (
    r"\documentclass",
    r"\begin{document}",
    r"\usepackage",
    r"\section{",
    r"\section*{",
    r"\cvsection",
    r"\resumeSubheading",
    r"\cventry",
)


def is_latex_content(text: str) -> bool:
    """Return True if text appears to be a LaTeX document or resume source."""
    if not text:
        return False
    hits = sum(1 for marker in LATEX_MARKERS if marker in text)
    return hits >= 2 or (r"\documentclass" in text) or (r"\begin{document}" in text)


def _skip_optional_bracket(text: str, idx: int) -> int:
    n = len(text)
    while idx < n and text[idx].isspace():
        idx += 1
    if idx < n and text[idx] == "[":
        depth = 1
        idx += 1
        while idx < n and depth > 0:
            if text[idx] == "[":
                depth += 1
            elif text[idx] == "]":
                depth -= 1
            idx += 1
    return idx


def _read_balanced_arg(text: str, idx: int) -> tuple[str | None, int]:
    n = len(text)
    while idx < n and text[idx].isspace():
        idx += 1
    if idx >= n or text[idx] != "{":
        return None, idx
    depth = 1
    idx += 1
    start = idx
    while idx < n and depth > 0:
        ch = text[idx]
        if ch == "\\" and idx + 1 < n:
            idx += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:idx], idx + 1
        idx += 1
    return text[start:], n


def _replace_macro(
    text: str,
    macro_names: tuple[str, ...],
    num_args: int,
    formatter,
    *,
    allow_star: bool = False,
) -> str:
    pattern = re.compile(
        r"\\(?:" + "|".join(re.escape(m) for m in macro_names) + r")" + (r"\*?" if allow_star else r"") + r"(?![a-zA-Z])"
    )
    out: list[str] = []
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        cursor = _skip_optional_bracket(text, m.end())
        args: list[str] = []
        ok = True
        for _ in range(num_args):
            arg, next_cursor = _read_balanced_arg(text, cursor)
            if arg is None:
                ok = False
                break
            args.append(arg)
            cursor = next_cursor
        if ok:
            out.append(formatter(*args))
            pos = cursor
        else:
            out.append(m.group(0))
            pos = m.end()
    return "".join(out)


def extract_latex_text(tex_source: str) -> str:
    """Convert a LaTeX (.tex) resume/CV into clean ATS-parseable plain text."""
    # 1. Strip unescaped % comments while preserving escaped \%.
    body = re.sub(r"(?<!\\)%[^\n]*", "", tex_source.replace("\r\n", "\n"))

    # 2. Isolate \begin{document} ... \end{document} if present to drop preamble noise.
    begin_m = re.search(r"\\begin\{document\}", body)
    if begin_m:
        body = body[begin_m.end() :]
    end_m = re.search(r"\\end\{document\}", body)
    if end_m:
        body = body[: end_m.start()]

    # 3. Unescape standard LaTeX punctuation & formatting tokens.
    body = body.replace(r"\\", "\n")
    body = body.replace(r"\newline", "\n").replace(r"\par", "\n\n")
    for escaped, plain in (
        (r"\%", "%"),
        (r"\&", "&"),
        (r"\$", "$"),
        (r"\_", "_"),
        (r"\#", "#"),
        (r"\textbar", "|"),
        (r"\textbullet", "-"),
        (r"\bullet", "-"),
        (r"\cdot", "·"),
        ("~", " "),
        ("---", "-"),
        ("--", "-"),
    ):
        body = body.replace(escaped, plain)

    # 4. Expand multi-argument resume/CV and hyperlink macros (inside-out handles nesting).
    for _ in range(3):
        body = _replace_macro(
            body,
            ("href",),
            2,
            lambda url, label: f"{label.strip()} ({url.strip()})" if label.strip() else url.strip(),
        )
        body = _replace_macro(body, ("url",), 1, lambda url: url.strip())
        body = _replace_macro(
            body,
            ("section", "cvsection"),
            1,
            lambda title: f"\n\n{title.strip()}\n",
            allow_star=True,
        )
        body = _replace_macro(
            body,
            ("subsection", "subsubsection"),
            1,
            lambda title: f"\n{title.strip()}\n",
            allow_star=True,
        )
        body = _replace_macro(
            body,
            ("resumeSubheading",),
            4,
            lambda a, b, c, d: f"\n{a.strip()} | {b.strip()} | {c.strip()} | {d.strip()}\n",
        )
        body = _replace_macro(
            body,
            ("resumeProjectHeading",),
            2,
            lambda a, b: f"\n{a.strip()} | {b.strip()}\n",
        )
        body = _replace_macro(
            body,
            ("cventry",),
            6,
            lambda a, b, c, d, e, f: "\n"
            + " | ".join(part.strip() for part in (b, c, a, d, e, f) if part.strip())
            + "\n",
        )
        body = _replace_macro(
            body,
            ("resumeItem", "cvitem"),
            1,
            lambda item: f"\n- {item.strip()}\n",
        )
        body = _replace_macro(
            body,
            ("textbf", "textit", "emph", "underline", "textsc", "text", "textrm", "texttt", "small", "large", "Large", "Huge", "huge", "bf", "scshape"),
            1,
            lambda inner: inner,
        )

    # 5. Convert \item markers into standard bullet lines and strip remaining environments/commands.
    body = re.sub(r"\\item(?:\[[^\]]*\])?\s*", "\n- ", body)
    body = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?(?:\{[^}]*\})*", "\n", body)
    body = re.sub(r"\\vspace\*?\{[^}]*\}", "\n", body)
    body = re.sub(r"\\hspace\*?\{[^}]*\}", " ", body)
    body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", body)
    body = body.replace("{", "").replace("}", "")
    return _clean_text(body)


def extract_cv_upload(filename: str, content: bytes) -> ExtractedCV:
    """Extract CV plain text + format metadata from PDF, DOCX, LaTeX, MD, or TXT bytes."""
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        text = _clean_text(_extract_pdf(content))
        cv_format = "pdf"
        raw_source = None
    elif lower.endswith(".docx"):
        text = _clean_text(_extract_docx(content))
        cv_format = "docx"
        raw_source = None
    elif lower.endswith((".tex", ".latex")):
        raw_source = content.decode("utf-8", errors="replace")
        text = extract_latex_text(raw_source)
        cv_format = "latex"
    elif lower.endswith((".md", ".markdown")):
        raw_source = content.decode("utf-8", errors="replace")
        if is_latex_content(raw_source):
            text = extract_latex_text(raw_source)
            cv_format = "latex"
        else:
            text = _clean_text(raw_source)
            cv_format = "markdown"
            raw_source = None
    elif lower.endswith(".txt"):
        raw_text = content.decode("utf-8", errors="replace")
        if is_latex_content(raw_text):
            text = extract_latex_text(raw_text)
            cv_format = "latex"
            raw_source = raw_text
        else:
            text = _clean_text(raw_text)
            cv_format = "text"
            raw_source = None
    else:
        raise CVExtractionError(
            "Unsupported CV file type. Upload a .pdf, .docx, .tex, .md, or .txt file."
        )

    if len(text) < 20:
        raise CVExtractionError("Uploaded CV contains too little readable text.")
    return ExtractedCV(plain_text=text, cv_format=cv_format, raw_source=raw_source)


def extract_text_from_upload(filename: str, content: bytes) -> str:
    """Extract normalized plain text from PDF, DOCX, LaTeX, MD, or TXT bytes."""
    return extract_cv_upload(filename, content).plain_text


def _extract_pdf(content: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    except Exception as exc:
        raise CVExtractionError(f"Could not read PDF file: {exc}") from exc


def _extract_docx(content: bytes) -> str:
    try:
        doc = Document(BytesIO(content))
        parts: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)
    except Exception as exc:
        raise CVExtractionError(f"Could not read DOCX file: {exc}") from exc


def _clean_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.replace("\r\n", "\n").splitlines()]
    collapsed = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()
