-- EduGraph relational schema for PostgreSQL (Supabase)
--
-- SOURCE OF TRUTH: SQLAlchemy models in backend/app/models (this file was
-- generated from them). The managed way to apply the same schema is:
--     cd backend && alembic upgrade head
-- Prefer alembic for deployments; use this DDL for manual setup
-- (e.g. pasting into the Supabase SQL Editor on an EMPTY database).
--
-- Databases used by EduGraph:
--   1. PostgreSQL (Supabase)  - system of record: all tables below.
--   2. SQLite (fallback)      - same schema, created automatically at startup
--                              when DATABASE_URL=sqlite:///... (dev/tests).
--   3. Neo4j (OPTIONAL)       - derived skill graph, no tables; constraints
--                              created at startup, API degrades gracefully.
--
-- How to apply on Supabase (database "postgres" already exists, no
-- CREATE DATABASE needed): SQL Editor -> New query -> paste -> Run.
-- For a local PostgreSQL server, create the database first:
--     CREATE DATABASE edugraph;
-- then: psql -d edugraph -f docs/database-schema.sql
--
-- If you apply this DDL manually and later want alembic, mark the schema as
-- current instead of running migrations:
--     cd backend && alembic stamp 0005_upload_quotas
--

CREATE TABLE career_roles (
	id SERIAL NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	description TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_career_roles_name ON career_roles (name);

CREATE TABLE courses (
	id SERIAL NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	provider VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE curriculum_subjects (
	id SERIAL NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	university VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE learning_resources (
	id SERIAL NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	url VARCHAR(1024), 
	resource_type VARCHAR(64), 
	description TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE skills (
	id SERIAL NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	category VARCHAR(100) NOT NULL, 
	aliases JSON NOT NULL, 
	description TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_skills_category ON skills (category);
CREATE UNIQUE INDEX ix_skills_name ON skills (name);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(320) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	full_name VARCHAR(255) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	role VARCHAR(32) DEFAULT 'student' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	action VARCHAR(128) NOT NULL, 
	entity_type VARCHAR(64) NOT NULL, 
	entity_id INTEGER, 
	metadata_json JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE TABLE career_skills (
	id SERIAL NOT NULL, 
	career_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	importance FLOAT NOT NULL, 
	target_proficiency FLOAT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (career_id, skill_id), 
	FOREIGN KEY(career_id) REFERENCES career_roles (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE classrooms (
	id SERIAL NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	teacher_user_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(teacher_user_id) REFERENCES users (id)
);
CREATE INDEX ix_classrooms_teacher_user_id ON classrooms (teacher_user_id);

CREATE TABLE course_skills (
	id SERIAL NOT NULL, 
	course_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (course_id, skill_id), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE curriculum_skills (
	id SERIAL NOT NULL, 
	subject_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (subject_id, skill_id), 
	FOREIGN KEY(subject_id) REFERENCES curriculum_subjects (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE resource_skills (
	id SERIAL NOT NULL, 
	resource_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (resource_id, skill_id), 
	FOREIGN KEY(resource_id) REFERENCES learning_resources (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE skill_prerequisites (
	id SERIAL NOT NULL, 
	skill_id INTEGER NOT NULL, 
	prerequisite_skill_id INTEGER NOT NULL, 
	weight DOUBLE PRECISION NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (skill_id, prerequisite_skill_id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id), 
	FOREIGN KEY(prerequisite_skill_id) REFERENCES skills (id)
);

CREATE TABLE assessments (
	id SERIAL NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	description TEXT, 
	skill_id INTEGER NOT NULL, 
	career_id INTEGER, 
	classroom_id INTEGER NOT NULL, 
	duration_minutes INTEGER, 
	passing_score FLOAT NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	fullscreen_required BOOLEAN NOT NULL, 
	tab_switch_monitoring BOOLEAN NOT NULL, 
	max_violations INTEGER, 
	created_by INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id), 
	FOREIGN KEY(career_id) REFERENCES career_roles (id), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);
CREATE INDEX ix_assessments_classroom_id ON assessments (classroom_id);
CREATE INDEX ix_assessments_skill_id ON assessments (skill_id);
CREATE INDEX ix_assessments_status ON assessments (status);

CREATE TABLE student_profiles (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	university VARCHAR(255), 
	degree VARCHAR(255), 
	graduation_year INTEGER, 
	target_career_id INTEGER, 
	classroom_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(target_career_id) REFERENCES career_roles (id), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id)
);
CREATE INDEX ix_student_profiles_classroom_id ON student_profiles (classroom_id);
CREATE UNIQUE INDEX ix_student_profiles_user_id ON student_profiles (user_id);

CREATE TABLE assessment_attempts (
	id SERIAL NOT NULL, 
	assessment_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	auto_submitted BOOLEAN NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	deadline_at TIMESTAMP WITH TIME ZONE, 
	raw_score FLOAT NOT NULL, 
	max_score FLOAT NOT NULL, 
	percentage FLOAT NOT NULL, 
	passed BOOLEAN NOT NULL, 
	override_percentage FLOAT, 
	override_reason TEXT, 
	overridden_by INTEGER, 
	overridden_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (assessment_id, student_id, attempt_number), 
	FOREIGN KEY(assessment_id) REFERENCES assessments (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	FOREIGN KEY(overridden_by) REFERENCES users (id)
);
CREATE INDEX ix_assessment_attempts_assessment_id ON assessment_attempts (assessment_id);
CREATE INDEX ix_assessment_attempts_student_id ON assessment_attempts (student_id);

CREATE TABLE assessment_questions (
	id SERIAL NOT NULL, 
	assessment_id INTEGER NOT NULL, 
	question_type VARCHAR(16) NOT NULL, 
	prompt TEXT NOT NULL, 
	options JSON NOT NULL, 
	correct_option INTEGER NOT NULL, 
	difficulty VARCHAR(8) NOT NULL, 
	marks FLOAT NOT NULL, 
	explanation TEXT, 
	position INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(assessment_id) REFERENCES assessments (id)
);
CREATE INDEX ix_assessment_questions_assessment_id ON assessment_questions (assessment_id);

CREATE TABLE certifications (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	issuer VARCHAR(255), 
	issued_date DATE, 
	expiry_date DATE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id)
);
CREATE INDEX ix_certifications_student_id ON certifications (student_id);

CREATE TABLE documents (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	filename VARCHAR(255) NOT NULL, 
	storage_key VARCHAR(512) NOT NULL, 
	content_type VARCHAR(100), 
	size_bytes BIGINT DEFAULT '0' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	UNIQUE (storage_key)
);
CREATE INDEX ix_documents_student_id ON documents (student_id);

CREATE TABLE education (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	institution VARCHAR(255) NOT NULL, 
	degree VARCHAR(255), 
	start_date DATE, 
	end_date DATE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id)
);
CREATE INDEX ix_education_student_id ON education (student_id);

CREATE TABLE internships (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	company VARCHAR(255) NOT NULL, 
	role VARCHAR(255), 
	start_date DATE, 
	end_date DATE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id)
);
CREATE INDEX ix_internships_student_id ON internships (student_id);

CREATE TABLE learning_progress (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	resource_id INTEGER, 
	status VARCHAR(32) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	FOREIGN KEY(resource_id) REFERENCES learning_resources (id)
);
CREATE INDEX ix_learning_progress_student_id ON learning_progress (student_id);

CREATE TABLE projects (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	description TEXT, 
	url VARCHAR(1024), 
	start_date DATE, 
	end_date DATE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id)
);
CREATE INDEX ix_projects_student_id ON projects (student_id);

CREATE TABLE recommendations (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	recommendation_type VARCHAR(64) NOT NULL, 
	payload JSON NOT NULL, 
	rationale TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id)
);
CREATE INDEX ix_recommendations_student_id ON recommendations (student_id);

CREATE TABLE skill_evidence (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	source_table VARCHAR(64) NOT NULL, 
	source_id INTEGER NOT NULL, 
	strength FLOAT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_skill_evidence_source UNIQUE (student_id, skill_id, source_table, source_id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);
CREATE INDEX ix_skill_evidence_skill_id ON skill_evidence (skill_id);
CREATE INDEX ix_skill_evidence_student_id ON skill_evidence (student_id);

CREATE TABLE student_skills (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	proficiency FLOAT NOT NULL, 
	confidence FLOAT NOT NULL, 
	freshness FLOAT NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	computed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (student_id, skill_id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE teacher_notes (
	id SERIAL NOT NULL, 
	teacher_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	skill_id INTEGER, 
	note TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(teacher_id) REFERENCES users (id), 
	FOREIGN KEY(student_id) REFERENCES student_profiles (id), 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);
CREATE INDEX ix_teacher_notes_student_id ON teacher_notes (student_id);
CREATE INDEX ix_teacher_notes_teacher_id ON teacher_notes (teacher_id);

CREATE TABLE academic_records (
	id SERIAL NOT NULL, 
	education_id INTEGER NOT NULL, 
	subject VARCHAR(255) NOT NULL, 
	grade FLOAT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(education_id) REFERENCES education (id)
);
CREATE INDEX ix_academic_records_education_id ON academic_records (education_id);

CREATE TABLE assessment_answers (
	id SERIAL NOT NULL, 
	attempt_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	answer VARCHAR(64), 
	is_correct BOOLEAN, 
	marks_awarded FLOAT, 
	PRIMARY KEY (id), 
	UNIQUE (attempt_id, question_id), 
	FOREIGN KEY(attempt_id) REFERENCES assessment_attempts (id), 
	FOREIGN KEY(question_id) REFERENCES assessment_questions (id)
);
CREATE INDEX ix_assessment_answers_attempt_id ON assessment_answers (attempt_id);

CREATE TABLE assessment_events (
	id SERIAL NOT NULL, 
	attempt_id INTEGER NOT NULL, 
	event_type VARCHAR(24) NOT NULL, 
	detail VARCHAR(255), 
	occurred_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (attempt_id, event_type, occurred_at), 
	FOREIGN KEY(attempt_id) REFERENCES assessment_attempts (id)
);
CREATE INDEX ix_assessment_events_attempt_id ON assessment_events (attempt_id);
CREATE INDEX ix_assessment_events_event_type ON assessment_events (event_type);

CREATE TABLE document_processing_jobs (
	id SERIAL NOT NULL, 
	document_id INTEGER NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	extracted_text TEXT, 
	error_message TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id)
);
CREATE INDEX ix_document_processing_jobs_document_id ON document_processing_jobs (document_id);

