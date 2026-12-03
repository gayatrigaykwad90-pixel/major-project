# EduGraph API specification

Complete reference for the HTTP API served by the FastAPI backend
(`backend/app`). All application endpoints live under the `/api` prefix;
`GET /health` is the only top-level route. When the server is running, the
same schema is available interactively at `/docs` (Swagger UI) and
`/openapi.json`.

The endpoint table below is maintained alongside the FastAPI route dependencies.

## Authentication

- **Type:** JWT bearer — send `Authorization: Bearer <token>`.
  Signed HS256 with `JWT_SECRET`; default lifetime 60 minutes
  (`ACCESS_TOKEN_MINUTES`).
- **Obtain a token:** `POST /api/auth/login` → `200` (`TokenResponse`).
- **Register:** `POST /api/auth/register` creates a student account and queues a
  verification email; it returns `RegistrationResponse`, never a session token.
- **Teacher application:** `POST /api/auth/register/teacher` creates a pending
  teacher account, queues the same single-use email verification flow, and
  returns `TeacherRegistrationResponse`. Teacher API access requires both
  email verification and administrator approval. Registration never accepts
  an effective role or creates an administrator.
- **Verify:** `POST /api/auth/verify-email` with `{"token": "..."}` consumes a
  live single-use link. `POST /api/auth/resend-verification` with an email
  returns the same `202` response whether the address exists or not.
- Student login and authenticated student API calls require persisted
  `users.email_verified_at`. Teachers must be verified, approved, and active;
  pending, rejected, and suspended teacher accounts are blocked at login and
  on every authenticated teacher request.
- **Identity:** `GET /api/auth/me` derives the caller from the token —
  `{ "id", "email", "full_name", "role" }`. Clients never supply their own
  id or role.
- `POST /api/auth/register` always creates a `student` account.
  `POST /api/auth/register/teacher` is the only public teacher application
  path and always creates a pending `teacher`; clients cannot self-assign
  `placement_admin`.
- An expired, tampered, or unknown token answers `401 INVALID_TOKEN`
  (also for tokens whose `exp` is in the past). The web client reacts to any
  `401` on an authenticated call by ending the session (auto-logout).

## Roles and authorization

| Role | Access |
| --- | --- |
| `student` | Student-scoped endpoints (profile, documents, skills, graph, analysis, progress, curriculum, AI Coach). Every record is joined to the caller's own profile — other students' data is never returned. |
| `teacher` | `/api/teacher/*`. Students are reachable only through classrooms owned by the authenticated teacher. |
| `placement_admin` | `/api/admin/analytics/*`. Analytics are aggregate-only; classroom allocation endpoints expose classroom details and eligible teacher details, never student records. |
| *(any role)* | `GET /api/auth/me`, `GET /api/careers*`, `GET /api/graph/skills` |

Role-protected routes re-authorize **every request** against the role
persisted on the account (`users.role`), not the `role` claim in the token,
so a stale or forged claim grants nothing. Cross-role calls → `403`
(`FORBIDDEN`); missing/invalid credentials → `401`.

## Errors

Error bodies use a flat shape:

```json
{ "detail": "Invalid email or password", "error_code": "INVALID_CREDENTIALS" }
```

| Status | `error_code` | When |
| --- | --- | --- |
| 401 | `INVALID_TOKEN` | Missing, invalid, or expired JWT |
| 401 | `INVALID_CREDENTIALS` | Wrong email or password |
| 403 | `FORBIDDEN` | Wrong role, or a resource that is not yours |
| 404 | `NOT_FOUND` | Unknown id |
| 409 | `EMAIL_EXISTS` | Registering with an existing email |
| 422 | *(FastAPI validation list, no `error_code`)* | Malformed request body |
| 429 | `RATE_LIMITED` | Login or AI Coach rate limit exceeded |
| 503 | `AI_COACH_UNAVAILABLE` | Optional AI Coach provider is missing or unavailable |

## Rate limiting

- Failed logins are counted **per client IP** in a sliding window:
  `LOGIN_RATE_LIMIT_ATTEMPTS` (default **5**) attempts per
  `LOGIN_RATE_LIMIT_WINDOW_SECONDS` (default **900 s / 15 min**).
- Over the limit → `429` with a `Retry-After: <seconds>` header, checked
  **before** any credential verification. A successful login resets that
  IP's counter.
- State is in-process (stdlib only), matching the single-uvicorn-process
  deployment; a multi-worker deployment would need shared storage.
- AI Coach requests are limited to **10 per authenticated student per minute**.
  This is also in-process; multi-worker deployments need shared storage.

## Pagination

Collection endpoints accept `limit` (0–100, default 50) and `offset`.

## Complete endpoint reference

Auth column: `public` (no token), `authenticated` (any valid token),
or the required role. Request/response columns name the Pydantic schema
(`-` = none / plain dict).

| Method & path | Auth | Request body | Response model | Status |
| --- | --- | --- | --- | --- |
| `GET /api/admin/analytics/careers` | placement_admin | `-` | `-` | 200 |
| `GET /api/admin/analytics/classrooms` | placement_admin | `-` | `-` | 200 |
| `GET /api/admin/analytics/classrooms-with-careers` | placement_admin | `-` | `{classrooms: list[{classroom_id, classroom_name, career_role, teacher_id, teacher_name}]}` | 200 |
| `GET /api/admin/analytics/available-teachers` | placement_admin | `-` | `list[{id, email, full_name, is_active}]` | 200 |
| `POST /api/admin/analytics/classrooms/{classroom_id}/assign-teacher/{teacher_id}` | placement_admin | `-` | `dict` | 200 |
| `GET /api/admin/analytics/overview` | placement_admin | `-` | `-` | 200 |
| `GET /api/admin/teachers/approved` | placement_admin | `-` | `list[TeacherAccountResponse]` | 200 |
| `GET /api/admin/teachers/pending` | placement_admin | `-` | `list[TeacherAccountResponse]` | 200 |
| `POST /api/admin/teachers/{user_id}/approve` | placement_admin | `-` | `TeacherAccountResponse` | 200 |
| `POST /api/admin/teachers/{user_id}/reject` | placement_admin | `-` | `TeacherAccountResponse` | 200 |
| `POST /api/admin/teachers/{user_id}/suspend` | placement_admin | `-` | `TeacherAccountResponse` | 200 |
| `POST /api/ai/coach` | student | `CoachRequest` | `CoachResponse` | 200 |
| `POST /api/auth/login` | public | `LoginRequest` | `TokenResponse` | 200 |
| `GET /api/auth/me` | authenticated | `-` | `-` | 200 |
| `POST /api/auth/register` | public | `RegisterRequest` | `RegistrationResponse` | 201 |
| `POST /api/auth/register/teacher` | public | `TeacherRegisterRequest` | `TeacherRegistrationResponse` | 201 |
| `POST /api/auth/resend-verification` | public | `VerificationResendRequest` | `VerificationResponse` | 202 |
| `POST /api/auth/verify-email` | public | `EmailVerificationRequest` | `VerificationResponse` | 200 |
| `GET /api/assessments` | student | `-` | `list[dict]` | 200 |
| `GET /api/assessments/attempts/{attempt_id}` | student | `-` | `dict` | 200 |
| `GET /api/assessments/attempts/{attempt_id}/events` | student | `-` | `dict` | 200 |
| `POST /api/assessments/attempts/{attempt_id}/events` | student | `AttemptEventCreate` | `dict` | 201 |
| `PUT /api/assessments/attempts/{attempt_id}/answers` | student | `SaveAnswersRequest` | `dict` | 200 |
| `POST /api/assessments/attempts/{attempt_id}/submit` | student | `SubmitAttemptRequest` | `dict` | 200 |
| `GET /api/assessments/{assessment_id}/attempts` | student | `-` | `list[dict]` | 200 |
| `POST /api/assessments/{assessment_id}/attempts` | student | `-` | `dict` | 201 |
| `GET /api/careers` | authenticated | `-` | `list[CareerResponse]` | 200 |
| `GET /api/careers/{career_id}` | authenticated | `-` | `CareerResponse` | 200 |
| `GET /api/curriculum-gap` | student | `-` | `CurriculumGapResponse` | 200 |
| `GET /api/documents` | student | `-` | `list[DocumentResponse]` | 200 |
| `POST /api/documents/upload` | student | multipart `file` | `DocumentResponse` | 201 |
| `DELETE /api/documents/{document_id}` | student | `-` | `-` | 204 |
| `POST /api/gap-analysis` | student | `GapAnalysisRequest` | `{items: [...]}` | 200 |
| `GET /api/graph/skills` | authenticated | `-` | `{nodes, edges}` | 200 |
| `GET /api/graph/student/{student_id}` | authenticated | `-` | `{nodes, edges}` | 200 |
| `GET /api/learning-path` | student | `-` | `LearningPathResponse` | 200 |
| `GET /api/profile` | student | `-` | `ProfileResponse` | 200 |
| `PUT /api/profile` | student | `ProfileUpdate` | `ProfileResponse` | 200 |
| `GET /api/profile/certifications` | student | `-` | `list[CertificationRead]` | 200 |
| `POST /api/profile/certifications` | student | `CertificationCreate` | `CertificationRead` | 201 |
| `DELETE /api/profile/certifications/{resource_id}` | student | `-` | `-` | 204 |
| `PUT /api/profile/certifications/{resource_id}` | student | `CertificationCreate` | `CertificationRead` | 200 |
| `GET /api/profile/education` | student | `-` | `list[EducationRead]` | 200 |
| `POST /api/profile/education` | student | `EducationCreate` | `EducationRead` | 201 |
| `DELETE /api/profile/education/{resource_id}` | student | `-` | `-` | 204 |
| `PUT /api/profile/education/{resource_id}` | student | `EducationCreate` | `EducationRead` | 200 |
| `GET /api/profile/internships` | student | `-` | `list[InternshipRead]` | 200 |
| `POST /api/profile/internships` | student | `InternshipCreate` | `InternshipRead` | 201 |
| `DELETE /api/profile/internships/{resource_id}` | student | `-` | `-` | 204 |
| `PUT /api/profile/internships/{resource_id}` | student | `InternshipCreate` | `InternshipRead` | 200 |
| `GET /api/profile/ping` | student | `-` | `-` | 200 |
| `GET /api/profile/projects` | student | `-` | `list[ProjectRead]` | 200 |
| `POST /api/profile/projects` | student | `ProjectCreate` | `ProjectRead` | 201 |
| `DELETE /api/profile/projects/{resource_id}` | student | `-` | `-` | 204 |
| `PUT /api/profile/projects/{resource_id}` | student | `ProjectCreate` | `ProjectRead` | 200 |
| `GET /api/progress` | student | `-` | `list[ProgressResponse]` | 200 |
| `POST /api/progress` | student | `ProgressCreate` | `ProgressResponse` | 201 |
| `PUT /api/progress/{progress_id}` | student | `ProgressUpdate` | `ProgressResponse` | 200 |
| `GET /api/readiness` | student | `-` | `ReadinessResponse` | 200 |
| `GET /api/recommendations` | student | `-` | `list[RecommendationItem]` | 200 |
| `GET /api/skills` | student | `-` | `list[StudentSkillResponse]` | 200 |
| `POST /api/skills/commit` | student | `SkillExtractionCommitRequest` | `list[StudentSkillResponse]` | 200 |
| `POST /api/skills/extract` | student | `SkillExtractionRequest` | `list[SkillExtractionCandidate]` | 200 |
| `GET /api/skills/{skill_id}` | student | `-` | `StudentSkillDetail` | 200 |
| `GET /api/teacher/assessments` | teacher | `-` | `list[dict]` | 200 |
| `POST /api/teacher/assessments` | teacher | `AssessmentCreate` | `dict` | 201 |
| `GET /api/teacher/assessments/{assessment_id}` | teacher | `-` | `dict` | 200 |
| `PATCH /api/teacher/assessments/{assessment_id}` | teacher | `AssessmentUpdate` | `dict` | 200 |
| `POST /api/teacher/assessments/{assessment_id}/questions` | teacher | `QuestionCreate` | `dict` | 201 |
| `DELETE /api/teacher/assessments/{assessment_id}/questions/{question_id}` | teacher | `-` | `-` | 204 |
| `POST /api/teacher/assessments/{assessment_id}/publish` | teacher | `-` | `dict` | 200 |
| `POST /api/teacher/assessments/{assessment_id}/unpublish` | teacher | `-` | `dict` | 200 |
| `GET /api/teacher/assessments/{assessment_id}/results` | teacher | `-` | `dict` | 200 |
| `GET /api/teacher/assessments/{assessment_id}/attempts/{attempt_id}/events` | teacher | `-` | `dict` | 200 |
| `POST /api/teacher/assessments/{assessment_id}/attempts/{attempt_id}/override` | teacher | `OverrideRequest` | `dict` | 200 |
| `GET /api/teacher/classrooms` | teacher | `-` | `-` | 200 |
| `GET /api/teacher/students` | teacher | `-` | `-` | 200 |
| `GET /api/teacher/students/{student_id}` | teacher | `-` | `-` | 200 |
| `GET /api/teacher/students/{student_id}/notes` | teacher | `-` | `list[TeacherNoteResponse]` | 200 |
| `POST /api/teacher/students/{student_id}/notes` | teacher | `TeacherNoteCreate` | `TeacherNoteResponse` | 201 |
| `POST /api/what-if` | student | `WhatIfRequest` | `WhatIfResponse` | 200 |
| `GET /health` | public | `-` | `{"status": "ok"}` | 200 |

## Endpoint group notes

- **AI Coach** — `POST /api/ai/coach` accepts `{"message":"..."}` and
  returns `{answer, learn_first, referenced_skills, suggested_actions}`.
  The route requires the `student` role and derives all context from the
  authenticated user's own profile. It returns `503 AI_COACH_UNAVAILABLE`
  when the optional provider is missing, times out, fails, or returns an
  invalid response; deterministic analysis endpoints continue to work.
  Configure `LLM_API_KEY` (or `OPENAI_API_KEY`), optional `LLM_MODEL`, and
  optional `LLM_BASE_URL` in the ignored root `.env`. Only normalized,
  minimal student context is sent to the provider; no identifiers, raw
  evidence records, JWTs, or provider credentials are included. EduGraph's
  deterministic scoring and prerequisite-aware learning order remain the
  source of truth; the LLM only explains them.
- **Documents** — `POST /api/documents/upload` takes a multipart body with
  field `file`. The `DocumentResponse` embeds an optional `job`
  (`{id, status, extracted_text, error_message}`) describing asynchronous
  text extraction; `GET /api/documents` lists the caller's uploads.
  Upload abuse protection: each file is capped at `MAX_UPLOAD_BYTES`
  (`413 FILE_TOO_LARGE`); uploads are throttled per student
  (`429 RATE_LIMITED` with a `Retry-After` header after
  `UPLOAD_RATE_LIMIT_ATTEMPTS` per sliding window); and cumulative storage
  per student is bounded by `MAX_STORAGE_BYTES_PER_OWNER`
  (`413 STORAGE_QUOTA_EXCEEDED`).
  `DELETE /api/documents/{document_id}` removes the caller's own document
  together with its stored file and processing jobs, freeing quota. Other
  students' documents return `404`; teachers and placement admins are not
  exempt (`403`) — only the owning student may delete.
- **Skills** — `POST /api/skills/extract` matches text to the catalog with
  either `{document_id}` or `{raw_text}` and returns candidates
  (`skill_id, skill_name, matched_text, confidence, match_type`).
  `POST /api/skills/commit` persists the selected candidates
  (`{document_id, candidates: [...]}`) as the student's evidence.
  `GET /api/skills/{skill_id}` includes per-skill evidence history.
- **Graph** — `GET /api/graph/skills` returns the catalog graph (skills,
  careers, `PREREQUISITE_FOR` and `REQUIRES` edges). Student graphs are
  scoped: `student_id` resolves only through the caller's own profile, and
  the endpoint returns the same `{ "nodes": [], "edges": [] }` payload when
  the record is not the caller's, when Neo4j is unavailable, or when the
  query fails — PostgreSQL-backed features stay available either way.
- **Analysis** — `POST /api/gap-analysis` (`{career_id}`) returns
  `{"items": [{skill_id, skill_name, proficiency, target_proficiency, bucket}]}`.
  `POST /what-if` takes `{"improvements": {"<skill_id>": <new proficiency>}}`
  and returns `{current_score, simulated_score, delta, gaps}`.
  `GET /readiness` returns
  `{score, status: "not_enough_evidence" | "ready" | "developing" | "early_stage", gaps}`.
- **Progress** — `POST /api/progress` starts tracking a catalogued
  resource with `{"resource_id": 1}` and is idempotent for a student's
  existing resource. `PUT /api/progress/{id}` sets
  `status` ∈ `not_started | in_progress | completed | paused`.
- **Teacher** — all teacher endpoints require the `teacher` role; the
  server joins each requested student through a classroom owned by the
  authenticated teacher, so a student outside that classroom is not
  accessible (`403`/empty as applicable).
- **Assessments** — teachers author `Assessment` drafts (title, skill,
  classroom, duration, `passing_score`), attach `multiple_choice` /
  `true_false` questions, and publish. Students see only published
  assessments for their own enrolled classroom. `POST /{id}/attempts`
  resumes an in-progress attempt or opens the next one; answers autosave
  via `PUT .../answers`. Submission is graded deterministically
  (no ML/LLM) and folded into the existing evidence → proficiency →
  readiness pipeline. A duplicate submit answers `409
  ATTEMPT_ALREADY_SUBMITTED`; the stored result stays recoverable via
  `GET /api/assessments/attempts/{attempt_id}`. Exam-mode policy
  (`fullscreen_required`, `tab_switch_monitoring`, `max_violations`) is
  teacher-configured and server-enforced: the browser reports
  `TAB_SWITCH` / `WINDOW_BLUR` / `FULLSCREEN_EXIT` / `FOCUS_RETURN`
  events, but ownership, counts, and violation totals are re-derived
  from persisted rows on every call — reaching `max_violations` flags
  the attempt for teacher review and never deletes answers or the grade.
  Teachers read per-attempt events at
  `GET /api/teacher/assessments/{id}/attempts/{attempt_id}/events` and
  may record an auditable override (automated score preserved) via
  `POST .../override`.
- **Admin** — all admin endpoints require `placement_admin`. Analytics use
  career-grouped aggregate queries: per-career target-student counts,
  average readiness and common missing skills (`/careers`); institution
  totals and career-field distribution (`/overview`); class names with
  student counts only (`/classrooms`) — no student identifiers or individual
  records. Classroom allocation endpoints expose classroom and eligible
  teacher details but do not return student data.

## Examples

```http
POST /api/auth/register
{ "email": "student@example.com", "password": "choose-a-password", "full_name": "Ada Lovelace" }
201 { "message": "Account created. Check your email to verify it.", "verification_required": true }

POST /api/auth/register/teacher
{ "email": "teacher@university.example", "password": "choose-a-password", "confirm_password": "choose-a-password", "full_name": "Grace Hopper" }
201 { "message": "Teacher registration received. Verify your email; your account is awaiting administrator approval before you can sign in.", "verification_required": true, "approval_status": "pending" }

POST /api/auth/verify-email
{ "token": "one-time-link-token" }
200 { "message": "Email verified. Only active and approved accounts can sign in." }

POST /api/auth/login
{ "email": "student@example.com", "password": "choose-a-password" }
200 { "access_token": "eyJ...", "token_type": "bearer" }

GET /api/auth/me
Authorization: Bearer eyJ...
200 { "id": 3, "email": "student@example.com", "full_name": "Ada Lovelace", "role": "student" }

PUT /api/profile
{ "university": "Test University", "degree": "B.Tech CSE",
  "graduation_year": 2027, "target_career_id": 1 }
200 { "id": 1, "user_id": 3, "university": "Test University", ...,
      "profile_completion_pct": 60 }

POST /api/what-if
{ "improvements": { "4": 85 } }
200 { "current_score": 41.5, "simulated_score": 58.0, "delta": 16.5, "gaps": [...] }

401 (expired or tampered token)
{ "detail": "Invalid authentication credentials", "error_code": "INVALID_TOKEN" }

429 (sixth failed login within 15 minutes)
{ "detail": "Too many failed login attempts. Try again later.", "error_code": "RATE_LIMITED" }
Retry-After: 843
```

## Schema appendix (field lists)

- `LoginRequest(email, password)` · `RegisterRequest(email, password, full_name)`
  · `RegistrationResponse(message, verification_required)` ·
  `EmailVerificationRequest(token)` · `VerificationResendRequest(email)` ·
  `VerificationResponse(message)` · `TokenResponse(access_token, token_type)`
- `ProfileUpdate(university?, degree?, graduation_year?, target_career_id?)` ·
  `ProfileResponse(+ id, user_id, profile_completion_pct)`
- `EducationCreate/Read(start_date?, end_date?, institution, degree?[, id])` ·
  `ProjectCreate/Read(start_date?, end_date?, title, description?, url?[, id])` ·
  `CertificationCreate/Read(name, issuer?, issued_date?, expiry_date?[, id])` ·
  `InternshipCreate/Read(start_date?, end_date?, company, role?[, id])`
- `ProgressCreate(resource_id)` · `ProgressUpdate(status)` ·
  `ProgressResponse(id, student_id, resource_id?, status, created_at, updated_at)`
- `GapAnalysisRequest(career_id)` · `WhatIfRequest(improvements)`
  · `WhatIfResponse(current_score, simulated_score, delta, gaps)`
- `SkillExtractionRequest(document_id?, raw_text?)` ·
  `SkillExtractionCommitRequest(document_id, candidates)` ·
  `SkillExtractionCandidate(skill_id, skill_name, matched_text, confidence, match_type)` ·
  `StudentSkillResponse(skill_id, skill_name, proficiency, confidence, status)` ·
  `StudentSkillDetail(+ evidence[])`
- `CareerResponse(id, name, description?)` ·
  `RecommendationItem(id, title, url?, resource_type?, description?, skill_ids, relevance)` ·
  `LearningPathResponse(steps[])` · `CurriculumGapResponse(gaps[])` ·
  `TeacherNoteCreate(note, skill_id?)` ·
  `TeacherNoteResponse(id, teacher_id, student_id, skill_id?, note, created_at)`
