"""Verify all ported Antigravity skills under .agents/skills/proficiently-*."""

from pathlib import Path
import re

from app.services.skill_loader import SkillLoader

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_SKILLS = {
    "proficiently-setup",
    "proficiently-job-search",
    "proficiently-tailor-resume",
    "proficiently-cover-letter",
    "proficiently-apply",
    "proficiently-network-scan",
    "proficiently-jobsearch-telegram",
}

FORBIDDEN_CLAUDE_PATTERNS = [
    "mcp__claude-in-chrome",
    "Claude in Chrome",
    "/loop 1m /proficiently:",
    "~/.claude/settings.json",
    "tabs_context_mcp",
    "get_page_text",
    "AskUserQuestion",
]


def test_all_seven_skills_ported_with_valid_frontmatter():
    loader = SkillLoader(REPO_ROOT / ".agents")
    skills = loader.list_ported_skills()
    found_names = {s.name for s in skills}
    assert EXPECTED_SKILLS.issubset(found_names)

    for skill in skills:
        assert skill.name == skill.folder, f"Frontmatter name {skill.name} != folder {skill.folder}"
        assert len(skill.description.strip()) >= 20, f"Empty/short description on {skill.name}"


def test_no_claude_only_tooling_left_in_agents_directory():
    agents_dir = REPO_ROOT / ".agents"
    md_files = list(agents_dir.rglob("*.md"))
    assert len(md_files) >= 15

    for path in md_files:
        content = path.read_text(encoding="utf-8")
        for forbidden in FORBIDDEN_CLAUDE_PATTERNS:
            assert forbidden not in content, f"Found '{forbidden}' in {path}"


def test_skill_frontmatter_starts_with_yaml_header():
    skills_dir = REPO_ROOT / ".agents" / "skills"
    for folder in EXPECTED_SKILLS:
        skill_md = skills_dir / folder / "SKILL.md"
        assert skill_md.exists(), f"Missing {skill_md}"
        text = skill_md.read_text(encoding="utf-8")
        assert re.match(r"^---\r?\nname:\s*" + re.escape(folder) + r"\r?\n", text), (
            f"{skill_md} missing valid YAML frontmatter name={folder}"
        )
