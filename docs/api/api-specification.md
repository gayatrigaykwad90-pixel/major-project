# API overview

All endpoints are under `/api`. Authentication uses a JWT bearer token, except
`POST /auth/register` and `POST /auth/login`. Collection endpoints accept
`limit` and `offset`. A role-protected endpoint authorizes against the role persisted on the
account (`users.role`), not the `role` claim in the token, so a stale or altered token cannot
grant elevated access.

| Group | Endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Profile | `GET, PUT /profile`; `GET /profile/ping`; CRUD `/profile/education`, `/projects`, `/certifications`, `/internships` |
| Documents | `GET /documents`, `POST /documents/upload` |
| Skills | `GET /skills`, `GET /skills/{id}`, `POST /skills/extract`, `POST /skills/commit` |
| Graph | `GET /graph/skills`, `GET /graph/student/{id}` |
| Careers | `GET /careers`, `GET /careers/{id}` |
| Analysis | `POST /gap-analysis`, `GET /recommendations`, `GET /learning-path`, `GET /readiness`, `POST /what-if` |
| Progress | `GET /progress`, `PUT /progress/{id}` |
| Curriculum | `GET /curriculum-gap` |

Errors use `{"detail": "...", "error_code": "..."}`.

`GET /graph/student/{id}` returns `{ "nodes": [], "edges": [] }` for the
authenticated student's own graph. The endpoint returns the same empty payload
when Neo4j is unavailable so PostgreSQL-backed features remain available.

## Teacher endpoints

All teacher endpoints require the `teacher` role. The server joins each requested
student through a classroom owned by the authenticated teacher; a student outside
that classroom is not accessible.

| Endpoint | Description |
| --- | --- |
| `GET /teacher/students` | Classroom student list with target career, readiness, and top gaps |
| `GET /teacher/classrooms` | Classrooms owned by the authenticated teacher with student counts |
| `GET /teacher/students/{id}` | Student skill, gap, evidence, and recommendation detail |
| `POST /teacher/students/{id}/notes` | Create general or skill-specific guidance |
| `GET /teacher/students/{id}/notes` | Guidance history |

## Admin aggregate endpoints

These endpoints require the `placement_admin` role. They must use career-grouped
aggregate queries and must never return student IDs, names, individual readiness
scores, notes, or raw student-skill records.

| Endpoint | Description |
| --- | --- |
| `GET /admin/analytics/careers` | Per career: target-student count, average readiness, common missing skills |
| `GET /admin/analytics/overview` | Totals (students, teachers, classrooms) and career-field distribution |
| `GET /admin/analytics/classrooms` | Class names with student counts — no student or user identifiers |

`POST /progress` starts tracking a catalogued learning resource with
`{"resource_id": 1}`. It is idempotent for a student's existing resource.
Student registration always creates a `student` role. Teacher and placement
admin roles are assigned by an operator; clients cannot self-assign privileges.
