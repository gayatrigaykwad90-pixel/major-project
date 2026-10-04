from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.certification import Certification
from app.models.education import Education
from app.models.internship import Internship
from app.models.project import Project
from app.models.user import User
from app.schemas.student import (
    CertificationCreate,
    CertificationRead,
    EducationCreate,
    EducationRead,
    InternshipCreate,
    InternshipRead,
    ProfileResponse,
    ProfileUpdate,
    ProjectCreate,
    ProjectRead,
)
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])
@router.get("/ping")
def ping(user: User = Depends(require_role("student"))):
    return {"status": "ok", "user_id": user.id}

def _response(db: Session, user: User) -> dict:
    profile = profile_service.get_profile(db, user.id)
    return {"id": profile.id, "user_id": profile.user_id, "university": profile.university,
            "degree": profile.degree, "graduation_year": profile.graduation_year,
            "target_career_id": profile.target_career_id,
            "profile_completion_pct": profile_service.profile_completion_pct(db, profile)}

@router.get("", response_model=ProfileResponse)
def get_profile(db: Session = Depends(get_db), user: User = Depends(require_role("student"))): return _response(db, user)
@router.put("", response_model=ProfileResponse)
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile_service.update_profile(db, user.id, payload.model_dump(exclude_unset=True))
    return _response(db, user)

@router.get("/education", response_model=list[EducationRead])
def list_education(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.list_education(db, profile_service.get_profile(db, user.id))
@router.post("/education", response_model=EducationRead, status_code=201)
def create_education(payload: EducationCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.create_education(db, profile_service.get_profile(db, user.id), payload.model_dump())
@router.put("/education/{resource_id}", response_model=EducationRead)
def update_education(resource_id: int, payload: EducationCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.update_owned_resource(db, Education, profile_service.get_profile(db, user.id), resource_id, payload.model_dump())
@router.delete("/education/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_education(resource_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile_service.delete_owned_resource(db, Education, profile_service.get_profile(db, user.id), resource_id)
    return Response(status_code=204)

@router.get("/projects", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.list_projects(db, profile_service.get_profile(db, user.id))
@router.post("/projects", response_model=ProjectRead, status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.create_project(db, profile_service.get_profile(db, user.id), payload.model_dump())
@router.put("/projects/{resource_id}", response_model=ProjectRead)
def update_project(resource_id: int, payload: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.update_owned_resource(db, Project, profile_service.get_profile(db, user.id), resource_id, payload.model_dump())
@router.delete("/projects/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(resource_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile_service.delete_owned_resource(db, Project, profile_service.get_profile(db, user.id), resource_id)
    return Response(status_code=204)

@router.get("/certifications", response_model=list[CertificationRead])
def list_certifications(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.list_certifications(db, profile_service.get_profile(db, user.id))
@router.post("/certifications", response_model=CertificationRead, status_code=201)
def create_certification(payload: CertificationCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.create_certification(db, profile_service.get_profile(db, user.id), payload.model_dump())
@router.put("/certifications/{resource_id}", response_model=CertificationRead)
def update_certification(resource_id: int, payload: CertificationCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.update_owned_resource(db, Certification, profile_service.get_profile(db, user.id), resource_id, payload.model_dump())
@router.delete("/certifications/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(resource_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile_service.delete_owned_resource(db, Certification, profile_service.get_profile(db, user.id), resource_id)
    return Response(status_code=204)

@router.get("/internships", response_model=list[InternshipRead])
def list_internships(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.list_internships(db, profile_service.get_profile(db, user.id))
@router.post("/internships", response_model=InternshipRead, status_code=201)
def create_internship(payload: InternshipCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.create_internship(db, profile_service.get_profile(db, user.id), payload.model_dump())
@router.put("/internships/{resource_id}", response_model=InternshipRead)
def update_internship(resource_id: int, payload: InternshipCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return profile_service.update_owned_resource(db, Internship, profile_service.get_profile(db, user.id), resource_id, payload.model_dump())
@router.delete("/internships/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_internship(resource_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile_service.delete_owned_resource(db, Internship, profile_service.get_profile(db, user.id), resource_id)
    return Response(status_code=204)
