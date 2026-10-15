"""Response contracts for placement-admin aggregate analytics."""

from pydantic import BaseModel, ConfigDict


class AdminResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CareerDistributionItem(AdminResponseModel):
    career_name: str
    student_count: int


class MissingSkillCount(AdminResponseModel):
    skill_name: str
    student_count: int


class CareerReadinessItem(AdminResponseModel):
    career_id: int
    career_name: str
    target_student_count: int
    average_readiness: float
    common_missing_skills: list[MissingSkillCount]


class SkillSignal(AdminResponseModel):
    skill_name: str
    student_count: int
    average_proficiency: float


class AggregateSkillGap(AdminResponseModel):
    skill_name: str
    student_count: int


class AssessmentSummary(AdminResponseModel):
    assessment_count: int
    graded_student_count: int | None
    average_percentage: float | None


class LearningActivity(AdminResponseModel):
    students_with_activity: int | None


class AdminAnalyticsOverviewResponse(AdminResponseModel):
    total_students: int | None
    total_teachers: int
    total_classrooms: int
    career_distribution: list[CareerDistributionItem]


class AdminDashboardResponse(AdminAnalyticsOverviewResponse):
    career_readiness: list[CareerReadinessItem]
    aggregate_skill_gaps: list[AggregateSkillGap]
    skill_signals: list[SkillSignal]
    assessment_summary: AssessmentSummary
    learning_activity: LearningActivity
    resource_catalog_count: int
    trends: None
    trend_note: str
