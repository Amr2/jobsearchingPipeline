"""Loads ported Proficiently Antigravity skills & shared references from .agents/."""

from pathlib import Path
import re

from app.config import get_settings
from app.schemas import PortedSkillInfo

PIPELINE_INTEGRATIONS = {
    "proficiently-setup": "Feeds CandidateProfile (CV + work history) and SearchProfile via /api/profiles/*",
    "proficiently-job-search": "Executes manual pipeline runs & Gemini ATS fit evaluation via /api/pipeline/run",
    "proficiently-tailor-resume": "Powers Gemini resume tailoring prompt via /api/jobs/{id}/tailor-resume",
    "proficiently-cover-letter": "Powers Gemini cover letter prompt via /api/jobs/{id}/cover-letter",
    "proficiently-network-scan": "Powers LinkedIn Connections.csv matching via /api/network/*",
    "proficiently-apply": "Guides Antigravity browser subagent form filling & updates /api/applications/{job_id}",
    "proficiently-jobsearch-telegram": "Optional chat bridge calling local /api/pipeline/run, /api/jobs, and /api/applications",
}


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not match:
        return {}
    block = match.group(1)
    result: dict[str, str] = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if ":" in line and not line.startswith(" "):
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip()
            if val in (">-", "|", ">", "|-"):
                folded: list[str] = []
                i += 1
                while i < len(lines) and (lines[i].startswith("  ") or lines[i].strip() == ""):
                    if lines[i].strip():
                        folded.append(lines[i].strip())
                    i += 1
                result[key] = " ".join(folded).strip()
                continue
            result[key] = val.strip('"').strip("'")
        i += 1
    return result


class SkillLoader:
    """Reads .agents/skills and .agents/shared directly from disk as single source of truth."""

    def __init__(self, agents_dir: Path | None = None):
        self.agents_dir = agents_dir or get_settings().agents_dir

    def get_fit_scoring_guide(self) -> str:
        return _read_text(self.agents_dir / "shared" / "references" / "fit-scoring.md")

    def get_priority_hierarchy(self) -> str:
        return _read_text(self.agents_dir / "shared" / "references" / "priority-hierarchy.md")

    def get_job_evaluation_guide(self) -> str:
        return _read_text(
            self.agents_dir / "skills" / "proficiently-job-search" / "scripts" / "evaluate-jobs.md"
        )

    def get_tailor_resume_guide(self) -> str:
        skill = _read_text(self.agents_dir / "skills" / "proficiently-tailor-resume" / "SKILL.md")
        script = _read_text(
            self.agents_dir / "skills" / "proficiently-tailor-resume" / "scripts" / "tailor-resume.md"
        )
        return f"{script}\n\n---\n\n{skill}".strip()

    def get_cover_letter_guide(self) -> str:
        skill = _read_text(self.agents_dir / "skills" / "proficiently-cover-letter" / "SKILL.md")
        script = _read_text(
            self.agents_dir / "skills" / "proficiently-cover-letter" / "scripts" / "write-cover-letter.md"
        )
        return f"{script}\n\n---\n\n{skill}".strip()

    def list_ported_skills(self) -> list[PortedSkillInfo]:
        skills_root = self.agents_dir / "skills"
        if not skills_root.exists():
            return []
        items: list[PortedSkillInfo] = []
        for skill_dir in sorted(skills_root.iterdir()):
            if not skill_dir.is_dir():
                continue
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.exists():
                continue
            meta = _parse_frontmatter(_read_text(skill_md))
            name = meta.get("name", skill_dir.name)
            description = meta.get("description", "")
            items.append(
                PortedSkillInfo(
                    name=name,
                    description=description,
                    folder=skill_dir.name,
                    skill_path=str(skill_md.relative_to(self.agents_dir.parent)).replace("\\", "/"),
                    has_scripts=(skill_dir / "scripts").exists(),
                    pipeline_integration=PIPELINE_INTEGRATIONS.get(
                        name, "Available as workspace Antigravity skill"
                    ),
                )
            )
        return items
