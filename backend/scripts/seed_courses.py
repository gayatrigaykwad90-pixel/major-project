"""Idempotently seed sample courses, subjects, and their covered skills."""
from app.database import SessionLocal
from app.models.course import Course, CourseSkill
from app.models.curriculum import CurriculumSubject, CurriculumSkill
from app.models.learning_resource import LearningResource, ResourceSkill
from app.models.skill import Skill
from scripts._seed import get_or_create

COURSES = {
    "Python Foundations": ["Python", "Data Structures", "Algorithms", "Git"],
    "Web APIs with FastAPI": ["FastAPI", "REST APIs", "PostgreSQL", "Authentication"],
    "Applied Data Analysis": ["SQL", "Pandas", "Statistics", "Data Visualization"],
}
SUBJECTS = {
    "Data Structures and Algorithms": ["Data Structures", "Algorithms", "C++"],
    "Database Management Systems": ["SQL", "PostgreSQL", "Database Design"],
    "Software Engineering": ["Testing", "Git", "Object-Oriented Programming", "Agile"],
}

def _skill(db, name): return db.query(Skill).filter_by(name=name).one()

def seed_courses() -> tuple[int, int]:
    with SessionLocal() as db:
        for title, names in COURSES.items():
            course = get_or_create(db, Course, name=title, defaults={"provider": "EduGraph Academy"})
            resource = get_or_create(db, LearningResource, title=title, defaults={
                "resource_type": "course", "description": f"Recommended course covering {', '.join(names)}"
            })
            for name in names:
                skill = _skill(db, name)
                get_or_create(db, CourseSkill, course_id=course.id, skill_id=skill.id)
                get_or_create(db, ResourceSkill, resource_id=resource.id, skill_id=skill.id)
        for name, names in SUBJECTS.items():
            subject = get_or_create(db, CurriculumSubject, name=name, defaults={"university": "Demo University"})
            for skill_name in names:
                skill = _skill(db, skill_name)
                get_or_create(db, CurriculumSkill, subject_id=subject.id, skill_id=skill.id)
        db.commit()
    return len(COURSES), len(SUBJECTS)

if __name__ == "__main__":
    courses, subjects = seed_courses()
    print(f"Seeded {courses} courses and {subjects} curriculum subjects.")
