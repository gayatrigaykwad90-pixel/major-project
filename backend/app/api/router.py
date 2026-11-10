from fastapi import APIRouter

from app.api.routes import (
    admin,
    ai_coach,
    assessments,
    auth,
    careers,
    curriculum,
    documents,
    enrollment,
    gap_analysis,
    graph,
    learning_path,
    profile,
    progress,
    readiness,
    recommendations,
    skills,
    student_dashboard,
    teacher,
    what_if,
)

api_router = APIRouter()
for route in (
    auth.router,
    student_dashboard.router,
    ai_coach.router,
    profile.router,
    documents.router,
    skills.router,
    graph.router,
    careers.router,
    gap_analysis.router,
    recommendations.router,
    learning_path.router,
    readiness.router,
    what_if.router,
    progress.router,
    curriculum.router,
    assessments.router,
    teacher.router,
    enrollment.student_router,
    enrollment.teacher_router,
    enrollment.admin_router,
    admin.router,
):
    api_router.include_router(route)
