"""Ported Antigravity skills discovery endpoint."""

from fastapi import APIRouter

from app.schemas import PortedSkillInfo
from app.services.skill_loader import SkillLoader

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("", response_model=list[PortedSkillInfo])
def list_ported_skills() -> list[PortedSkillInfo]:
    """Inspect .agents/skills/proficiently-* directly from disk."""
    return SkillLoader().list_ported_skills()
