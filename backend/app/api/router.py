from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    careers,
    curriculum,
    documents,
    gap_analysis,
    graph,
    learning_path,
    profile,
    progress,
    readiness,
    recommendations,
    skills,
    teacher,
    what_if,
)

api_router = APIRouter()
for route in (auth.router, profile.router, documents.router, skills.router, graph.router, careers.router,
              gap_analysis.router, recommendations.router, learning_path.router, readiness.router,
              what_if.router, progress.router, curriculum.router, teacher.router, admin.router):
    api_router.include_router(route)
