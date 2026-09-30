"""Project all Postgres reference and student data into Neo4j."""
from app.database import SessionLocal
from app.graph.graph_builder import initialize_schema, sync_reference_graph, sync_student_skills
from app.models.student import StudentProfile


def seed_neo4j() -> bool:
	if not initialize_schema():
		return False
	with SessionLocal() as db:
		if not sync_reference_graph(db):
			return False
		for profile in db.query(StudentProfile).all():
			sync_student_skills(db, profile.id)
	return True


if __name__ == "__main__":
	print("Neo4j graph seed completed." if seed_neo4j() else "Neo4j graph seed skipped.")

