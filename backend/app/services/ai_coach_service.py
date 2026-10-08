"""Ground a one-turn LLM coaching answer in one student's EduGraph state."""

import json
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.ai.llm.client import LLMClient, LLMError
from app.ai.llm.coach_prompt import COACH_SYSTEM_PROMPT
from app.models.career import CareerRole
from app.models.skill import Skill, SkillPrerequisite
from app.models.student_skill import SkillEvidence, StudentSkill
from app.services.career_service import get_career
from app.services.learning_path_service import PREREQUISITE_TARGET, learning_path
from app.services.profile_service import get_profile
from app.services.readiness_service import readiness
from app.services.recommendation_service import recommendations

logger = logging.getLogger(__name__)

EVIDENCE_SOURCE_LABELS = {
    "documents": "resume document",
    "courses": "course",
    "projects": "project",
}


class CoachUnavailable(RuntimeError):
    """The optional provider is not configured or did not return valid output."""


class _CoachModelReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=4000)
    referenced_skills: list[str] = Field(default_factory=list, max_length=12)
    suggested_actions: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("answer")
    @classmethod
    def answer_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Answer must not be blank")
        return value


def _build_student_context(db: Session, user_id: int) -> dict[str, Any]:
    profile = get_profile(db, user_id)
    career: CareerRole | None = (
        get_career(db, profile.target_career_id) if profile.target_career_id else None
    )
    readiness_data = readiness(db, user_id)

    skill_rows = db.execute(
        select(StudentSkill, Skill.name)
        .join(Skill, Skill.id == StudentSkill.skill_id)
        .where(StudentSkill.student_id == profile.id)
        .order_by(Skill.name)
    ).all()
    skill_names = {row.skill_id: name for row, name in skill_rows}
    proficiency = {
        row.skill_id: max(0.0, min(1.0, float(row.proficiency) / 100.0))
        for row, _name in skill_rows
    }

    path_rows = learning_path(db, user_id, limit=100)
    path_by_id = {row["skill_id"]: row for row in path_rows}
    gaps = readiness_data.get("gaps", [])
    for gap in gaps:
        skill_names[gap["skill_id"]] = gap["skill_name"]
    for step in path_rows:
        skill_names[step["skill_id"]] = step["skill_name"]

    evidence_rows = db.execute(
        select(SkillEvidence, Skill.name)
        .join(Skill, Skill.id == SkillEvidence.skill_id)
        .where(SkillEvidence.student_id == profile.id)
        .order_by(Skill.name, SkillEvidence.id)
    ).all()
    evidence_by_skill: dict[str, dict[str, Any]] = {}
    for evidence, skill_name in evidence_rows:
        label = EVIDENCE_SOURCE_LABELS.get(evidence.source_table)
        if label is None:
            continue
        summary = evidence_by_skill.setdefault(
            skill_name, {"skill": skill_name, "sources": [], "evidence_count": 0}
        )
        summary["sources"].append(label)
        summary["evidence_count"] += 1

    prerequisite_skill = aliased(Skill)
    dependent_skill = aliased(Skill)
    prerequisite_rows = db.execute(
        select(SkillPrerequisite, dependent_skill.name, prerequisite_skill.name)
        .join(dependent_skill, dependent_skill.id == SkillPrerequisite.skill_id)
        .join(prerequisite_skill, prerequisite_skill.id == SkillPrerequisite.prerequisite_skill_id)
    ).all()
    path_ids = set(path_by_id)
    path_position = {row["skill_id"]: index for index, row in enumerate(path_rows)}
    prerequisite_edges = []
    for edge, dependent_name, prerequisite_name in prerequisite_rows:
        if edge.skill_id not in path_ids:
            continue
        observed = proficiency.get(edge.prerequisite_skill_id, 0.0)
        if observed >= PREREQUISITE_TARGET:
            state = "demonstrated"
        elif (
            edge.prerequisite_skill_id in path_ids
            and path_position[edge.prerequisite_skill_id] < path_position[edge.skill_id]
        ):
            state = "planned_before_dependent"
        else:
            state = "not_yet_demonstrated"
        prerequisite_edges.append(
            {
                "skill": dependent_name,
                "prerequisite": prerequisite_name,
                "state": state,
            }
        )

    resource_rows = recommendations(db, user_id, limit=5)
    resource_context = []
    for resource in resource_rows:
        covered = [
            skill_names[skill_id]
            for skill_id in resource.get("skill_ids", [])
            if skill_id in skill_names
        ]
        resource_context.append(
            {
                "title": resource["title"],
                "type": resource.get("resource_type"),
                "relevance": resource.get("relevance"),
                "skills": covered,
            }
        )

    gap_context = []
    for gap in gaps:
        step = path_by_id.get(gap["skill_id"], {})
        deficit = max(0.0, float(gap["target_proficiency"]) - float(gap["proficiency"]))
        gap_context.append(
            {
                "skill": gap["skill_name"],
                "proficiency": gap["proficiency"],
                "target_proficiency": gap["target_proficiency"],
                "importance": gap["importance"],
                "deficit": round(deficit, 4),
                "priority": step.get("priority"),
                "bucket": gap["bucket"],
            }
        )

    first = path_rows[0] if path_rows else None
    learn_first = None
    if first is not None:
        first_prerequisites = [
            edge["prerequisite"]
            for edge in prerequisite_edges
            if edge["skill"] == first["skill_name"]
        ]
        learn_first = {
            "skill": first["skill_name"],
            "rank": 1,
            "priority": first["priority"],
            "proficiency": first["proficiency"],
            "target_proficiency": first["target_proficiency"],
            "bucket": first["bucket"],
            "reason": first.get("reason")
            or (
                "First item in EduGraph's deterministic prerequisite-aware path; "
                "priority is career importance multiplied by skill deficit."
            ),
            "prerequisites": first_prerequisites,
        }

    return {
        "target_career": career.name if career else None,
        "readiness": {
            "score": readiness_data["score"],
            "status": readiness_data["status"],
        },
        "current_skills": [
            {
                "skill": name,
                "proficiency_percent": round(float(row.proficiency), 1),
                "confidence_percent": round(float(row.confidence), 1),
            }
            for row, name in skill_rows
        ],
        "skill_gaps": gap_context,
        "learn_first": learn_first,
        "learning_sequence": [
            {
                "skill": row["skill_name"],
                "priority": row["priority"],
                "bucket": row["bucket"],
                "reason": row.get("reason") or "Career requirement gap",
            }
            for row in path_rows[:12]
        ],
        "prerequisite_relationships": prerequisite_edges,
        "relevant_evidence": list(evidence_by_skill.values()),
        "recommended_resources": resource_context,
    }


def ask_coach(
    db: Session, user_id: int, message: str, client: LLMClient | None = None
) -> dict[str, Any]:
    llm = client or LLMClient()
    if not llm.configured:
        raise CoachUnavailable("LLM is not configured")

    context = _build_student_context(db, user_id)
    provider_input = json.dumps(
        {"question": message, "student_context": context}, separators=(",", ":")
    )
    try:
        raw = llm.chat(
            [
                {"role": "system", "content": COACH_SYSTEM_PROMPT},
                {"role": "user", "content": provider_input},
            ],
            temperature=0.0,
        )
        parsed = _CoachModelReply.model_validate_json(raw)
    except (LLMError, ValueError, ValidationError, TypeError) as exc:
        logger.warning("AI Coach provider response unavailable (%s)", type(exc).__name__)
        raise CoachUnavailable("Provider response could not be used") from None
    except Exception as exc:
        logger.warning("AI Coach provider request unavailable (%s)", type(exc).__name__)
        raise CoachUnavailable("Provider request failed") from None

    allowed_names = {
        item.casefold(): item
        for item in (
            [row["skill"] for row in context["current_skills"]]
            + [row["skill"] for row in context["skill_gaps"]]
            + [row["skill"] for row in context["learning_sequence"]]
            + [name for row in context["recommended_resources"] for name in row["skills"]]
        )
    }
    referenced_skills = []
    for name in parsed.referenced_skills:
        canonical = allowed_names.get(name.strip().casefold())
        if canonical is None:
            logger.warning("AI Coach response referenced a skill outside supplied context")
            raise CoachUnavailable("Provider response was not grounded in student context")
        if canonical not in referenced_skills:
            referenced_skills.append(canonical)

    return {
        "answer": parsed.answer,
        "learn_first": context["learn_first"],
        "referenced_skills": referenced_skills,
        "suggested_actions": parsed.suggested_actions,
    }
