# EduGraph — Complete Project Documentation

**Version:** 0.1.0 · **API prefix:** `/api` · **Last verified against repository:** working tree at commit `29f226e` plus uncommitted changes

> **Accuracy statement.** Every factual claim below was verified by reading the source code, introspecting the live FastAPI application (OpenAPI schema), inspecting SQLAlchemy metadata, and collecting the pytest suite. Where something is **not** present it is labelled **Not Currently Implemented** or **Not verified in the current repository**. Nothing here is aspirational. Two claims worth stating up front: the project contains **no trained machine-learning models**, and the **LLM client is not wired into any runtime code path** — see [§13](#13-ai--llm-features) and [§14](#14-machine-learning).

---

## Contents

1. [What EduGraph Is](#1-what-edugraph-is) · 2. [System Overview](#2-system-overview) · 3. [User Roles](#3-user-roles) · 4. [Student Experience](#4-student-experience) · 5. [Teacher Experience](#5-teacher-experience) · 6. [Admin Experience](#6-admin-experience) · 7. [Career System](#7-career-system) · 8. [Skill System](#8-skill-system) · 9. [Skill Gap Analysis](#9-skill-gap-analysis) · 10. [Readiness System](#10-readiness-system) · 11. [Recommendation Engine](#11-recommendation-engine) · 12. [Learning Paths](#12-learning-paths) · 13. [AI / LLM Features](#13-ai--llm-features) · 14. [Machine Learning](#14-machine-learning) · 15. [Graph / Neo4j](#15-graph--neo4j) · 16. [PostgreSQL Database](#16-postgresql-database) · 17. [Database Architecture](#17-database-architecture) · 18. [API Architecture](#18-api-architecture) · 19. [Authentication](#19-authentication) · 20. [Authorization & Security](#20-authorization--security) · 21. [Frontend Architecture](#21-frontend-architecture) · 22. [Backend Architecture](#22-backend-architecture) · 23. [Data Flows](#23-data-flows) · 24. [Testing](#24-testing) · 25. [Docker / Deployment](#25-docker--deployment) · 26. [CI/CD](#26-cicd) · 27. [Project Structure](#27-project-structure) · 28. [Domain Model](#28-domain-model) · 29. [Business Logic](#29-business-logic) · 30. [Current Capabilities](#30-current-capabilities) · 31. [Known Limitations](#31-known-limitations) · 32. [Production Readiness](#32-production-readiness) · 33. [Future Roadmap](#33-future-roadmap) · 34. [Glossary](#34-glossary) · 35. [Executive Summary](#35-executive-summary)

---

## 1. What EduGraph Is

| Property | Value |
|---|---|
| **Name** | EduGraph |
| **Purpose** | A student skill-intelligence platform that maps evidence of ability onto a canonical skill graph, compares it against career requirements, and produces prioritised skill gaps, readiness scores, learning paths, and what-if simulations. |
| **Problem it solves** | Students know what they have done (courses, projects, internships, certifications, a résumé) but cannot answer *"how far am I from this career, and what should I learn next, in what order?"* Most career tools ask students to self-rate. EduGraph derives proficiency from recorded evidence, weights career requirements, respects skill prerequisites, and shows the gap explicitly. |
| **Target users** | University students choosing or confirming a career direction; teachers monitoring assigned classes; placement administrators monitoring cohort-level analytics. |
| **Main value proposition** | Evidence-weighted, prerequisite-aware, **explainable** career-readiness analysis — every number traces to a documented deterministic rule. |
| **Primary workflow** | Upload résumé → extract text → extract and normalise skill candidates → student reviews and commits them → skills are scored from evidence → compared against career requirements → gaps are prioritised → a prerequisite-ordered learning path is produced → progress is tracked → readiness updates → the student explores "what if I learn X?" |

### High-level value chain

```
Evidence  →  Skills  →  Gaps  →  Readiness  →  Learning path  →  Progress  →  Updated readiness
(résumé,     (scored)  (vs.      (weighted    (prerequisite-     (tracked)     (recomputed)
 courses,                career)    coverage)     ordered)
 projects)
```

---
## 2. System Overview

```
┌──────────────┐   JSON + Bearer JWT    ┌──────────────────────────────┐
│   Browser    │ ────────────────────▶  │   FastAPI backend (uvicorn) │
│ React 18 SPA │ ◀────────────────────  │   16 routers / 39 paths      │
│  Vite 8      │                       │                              │
└──────────────┘                       │  routes → services →         │
                                       │  algorithms / ai / graph     │
                                       └───────┬───────────────┬───────┘
                                               │               │
                            ┌──────────────────▼──────┐  ┌─────▼──────────┐
                            │  PostgreSQL 16          │  │  Neo4j 5      │
                            │  (system of record)     │  │  (derived,    │
                            │  SQLAlchemy 2.0         │  │   optional)   │
                            └─────────────────────────┘  └────────────────┘
                                               │
                            ┌──────────────────▼──────────────────┐
                            │ Optional: MiniLM embeddings;        │
                            │ OpenAI-compatible LLM client        │
                            └─────────────────────────────────────┘
```

### Component responsibilities

| Component | Technology | Responsibility |
|---|---|---|
| **Frontend** | React 18 + Vite 8, plain JSX | Section-based SPA. Renders dashboards, makes all API calls, stores the JWT, enforces role-scoped navigation. |
| **Backend API** | FastAPI + uvicorn | Authentication, RBAC, validation, orchestration, error envelopes. |
| **Services** | Plain Python | Per-domain business logic (profile, skills, careers, gap analysis, readiness, recommendations, learning path, what-if, progress, curriculum, documents, teacher, admin). |
| **Algorithms** | Pure functions in `app/algorithms/` | Deterministic, unit-tested scoring: readiness, skill gap, ranking, path ordering, proficiency, confidence, freshness. |
| **AI layer** | `app/ai/` | Deterministic regex extraction + alias normalisation, optional MiniLM embeddings, and an *unwired* LLM client/parser/prompts. |
| **Graph layer** | `app/graph/` | Projects a subset of PostgreSQL into Neo4j; Cypher for missing prerequisites, shortest prerequisite paths, student subgraph. Degrades gracefully. |
| **ORM / DB** | SQLAlchemy 2.0 + Alembic | 26 tables. SQLite for dev/test, PostgreSQL 16 for containerised deployment. |
| **Auth** | `python-jose` (HS256) + `bcrypt` | Stateless bearer tokens, 60-minute expiry, per-request DB-backed role lookup. |

### Layering convention

```
api/routes/*.py      HTTP boundary: parsing, dependency injection, status codes
      │
services/*.py        Business orchestration and database access
      │
algorithms/*.py      Pure deterministic scoring (no I/O — directly unit-testable)
ai/*.py, graph/*.py   Optional / infrastructure concerns
models/*.py          SQLAlchemy ORM entities
schemas/*.py         Pydantic request/response contracts
```

Routes never contain scoring logic; algorithms never touch the database. This is what makes the test suite fast and the scoring rules independently verifiable.

---

## 3. User Roles

Roles live in `users.role` and are exactly three values: `student`, `teacher`, `placement_admin`.

> The administrator role is named **`placement_admin`**, not `admin`. This is the established value in the models, migration `0002_roles_and_classrooms`, tests, and docs; the UI labels it "Placement Admin".

### 3.1 Student — an individual learner

Owns one `student_profiles` row and can act only on it.

- Register, log in, edit own profile (`university`, `degree`, `graduation_year`, `target_career_id`).
- Upload documents; run the extract → review → commit skill pipeline.
- Declare and remove their own skills with self-assessed proficiency.
- View their own skills, gaps, readiness, recommendations, learning path, progress, curriculum gaps, what-if simulations, graph views.
- Manage own `education`, `internships`, `projects`, `certifications`.
- **Cannot** reach teacher or admin endpoints (`403`).
- **Cannot** read another student's data — student endpoints derive the profile from the token, not from a client-supplied ID.

### 3.2 Teacher — staff assigned to classrooms

Assigned via `classrooms.teacher_user_id`. There is no separate teacher table; a teacher is a `users` row with `role='teacher'`.

- View the classrooms assigned to them, and the roster of those classrooms with per-student readiness and gap summaries.
- View an individual student's detail **only if that student is enrolled in their classroom**.
- Read and write teacher notes about those students.
- **Cannot** access admin endpoints (`403`).
- **Cannot** access students outside their assigned classrooms — such requests return `404` (see [§20](#20-authorization--security)).

### 3.3 Placement Admin — institutional view

- Read organisation-level aggregates: total students, teachers, classrooms, career-field distribution.
- Read career analytics (per-career aggregate skill demand) and classroom analytics (class sizes).
- **Cannot** read individual student profiles, individual skills, or teacher notes (`403`).
- **Cannot** create or modify users, roles, or classrooms — see [§31](#31-known-limitations).

### 3.4 Role-permission comparison

| Capability | Student | Teacher | Placement Admin |
|---|:---:|:---:|:---:|
| Register / log in | ✅ | ✅ | ✅ |
| Read / edit own profile | ✅ | — | — |
| Manage own education/internships/projects/certifications | ✅ | — | — |
| Upload document | ✅ | — | — |
| Extract / commit skills | ✅ | — | — |
| Read skill & career catalogue | ✅ | — | — |
| Skill-gap analysis | ✅ | — | — |
| Readiness score | ✅ | — | — |
| Recommendations | ✅ | — | — |
| Learning path | ✅ | — | — |
| What-if simulation | ✅ | — | — |
| Curriculum gap | ✅ | — | — |
| Progress tracking | ✅ | — | — |
| Read *other* student's personal data | ❌ | scoped | ❌ |
| Assigned classroom roster | ❌ | ✅ | — |
| Assigned student detail | ❌ | ✅ | ❌ |
| Teacher notes (read/write) | ❌ | ✅ | ❌ |
| Organisation aggregates | ❌ | ❌ | ✅ |
| Career / classroom analytics | ❌ | ❌ | ✅ |
| Create users / roles / classrooms | ❌ | ❌ | ❌ *(not implemented)* |

### 3.5 Role navigation

`frontend/src/App.jsx` defines a per-role allowlist:

```js
const SECTIONS_FOR_ROLE = {
  student: ["Overview", "Skills", "Careers", "Skill gaps", "Learning path",
            "Profile", "Resume", "Recommendations", "Progress", "Curriculum", "What if"],
  teacher: ["Teacher dashboard", "Teacher students"],
  placement_admin: ["Admin dashboard", "Admin analytics"],
};
```

Navigation outside the allowlist is clamped to that role's home section. **This is explicitly a UX guard, not a security boundary** — the source comment says so, and it is accurate: every API call is re-authorised server-side, so a modified client still receives `401`/`403`/`404`.

---

## 4. Student Experience

### 4.1 Authentication and onboarding

Registration (`POST /api/auth/register`) creates a `users` row with `role='student'`, a linked `student_profiles` row, a hashed single-use email-verification token, and an outbox event in one database transaction. It does not issue a session. After the user consumes the emailed link at `POST /api/auth/verify-email`, they can sign in and the frontend calls `GET /api/auth/me` to display the server-derived identity. There is no self-service path to any other role — the role is fixed at registration.

### 4.2 Résumé upload and review pipeline

A deliberate **human-in-the-loop** design — the system never writes a skill the student has not approved.

```
POST /api/documents/upload  →  Document row + DocumentProcessingJob (status=queued)
                              →  synchronous processing: text extraction → clean_text
                              →  job.status='completed', job.extracted_text = <clean text>
POST /api/skills/extract    →  reads the latest completed job's text
                              →  deterministic + optional-embedding matching
                              →  returns SkillExtractionCandidate[]  (NOT yet persisted)
   ── student reviews the list in the UI ──
POST /api/skills/commit     →  student sends approved entries
                              →  student_skills rows written
```

Document parsing supports PDF and DOCX (`PyMuPDF`, `python-docx`). A scanned-image PDF with no extractable text fails the job with an explanatory message rather than silently returning nothing.

### 4.3 Profile

`GET/PUT /api/profile` reads and writes the student's own record: `university`, `degree`, `graduation_year`, and **`target_career_id`**. The target career anchors all downstream analysis — without it, readiness and gap analysis return the `not_enough_evidence` / empty state by design.

### 4.4 Skills

`GET /api/skills` returns the student's own skills with `proficiency`, `confidence`, `freshness`, and `status`. Progression to catalogue skills the student has not recorded happens through self-declaration with a self-assessed proficiency.

### 4.5 Career exploration

`GET /api/careers` (paginated, `limit`/`offset`) lists the catalogue; `GET /api/careers/{id}` returns one career with its requirements. The UI shows each career with a fit gauge derived from a per-career gap-analysis request.

### 4.6 Skill gaps, readiness, recommendations

`POST /api/gap-analysis` returns every requirement annotated with the student's proficiency, the normalised gap, and a `bucket` label (`missing` / `weak` / `moderate` / `strong`). `GET /api/readiness` returns the aggregate score and status. `GET /api/recommendations` returns ranked learning resources.

### 4.7 Learning path and progress

`GET /api/learning-path` returns unmet skills in prerequisite-first order with a computed `priority` per step. `GET/POST/PUT /api/progress` tracks per-resource status (`not_started` / `in_progress` / `completed`), feeding the progress indicator and dashboard activity list.

### 4.8 What-if analysis

`POST /api/what-if` takes `{skill_id: hypothetical_proficiency}` and returns `current_score`, `simulated_score`, `delta`, and re-scored gaps. It is **non-persistent**, constrained to skills the selected career actually requires, and restricted to values in `[0, 1]`.

### 4.9 Curriculum gap

`GET /api/curriculum-gap` compares target-career requirements against `curriculum_subjects` matched by university (university-agnostic subjects always included), returning uncovered requirements. **Grade-level filtering is not implemented.**

## 5. Teacher Experience

Teacher capability is scoped by classroom ownership, never by client-supplied identity.

- **Dashboard** (`GET /api/teacher/classrooms`) — the classrooms assigned to the authenticated teacher, each with a student count.
- **Roster** (`GET /api/teacher/students`) — students in those classrooms, each annotated with readiness and gap information.
- **Student detail** (`GET /api/teacher/students/{student_id}`) — full view of one enrolled student, permitted only when the student belongs to one of the teacher's classrooms; otherwise `404`.
- **Notes** (`GET`/`POST /api/teacher/students/{student_id}/notes`) — teacher notes attached to a student, optionally to a specific skill. Write access follows the same ownership check as read.

Every teacher endpoint uses `Depends(require_role("teacher"))`, and the ownership check is applied inside the service layer.

---

## 6. Admin Experience

The admin experience is deliberately **organisational**, not a personalised student view.

| Endpoint | Returns |
|---|---|
| `GET /api/admin/analytics/overview` | `total_students`, `total_teachers`, `total_classrooms`, `career_distribution` |
| `GET /api/admin/analytics/careers` | Per-career aggregate skill demand |
| `GET /api/admin/analytics/classrooms` | Class sizes as aggregates |

All three are gated by `Depends(require_role("placement_admin"))`. The admin surface returns **no individual student names or profiles** — a deliberate design decision recorded in `docs/architecture/access-control.md`, and the reason admin cannot reuse the student or teacher endpoints.

**Not Currently Implemented:** an admin UI or API for creating users, assigning roles, or managing classrooms. Provisioning is an operator/SQL or seed-script activity.

---

## 7. Career System

### 7.1 Catalog

Careers live in `career_roles` (`id`, `name`, `description`) with `name` unique. The seed script `backend/scripts/seed_careers.py` defines **18 careers**, each with a weighted skill requirement map: Backend Engineer, Frontend Engineer, Data Analyst, Machine Learning Engineer, DevOps Engineer, Full-Stack Developer, Data Engineer, Data Scientist, Cloud Engineer, Site Reliability Engineer, Security Analyst, NLP Engineer, Computer Vision Engineer, QA Automation Engineer, Database Administrator, Solutions Architect, Analytics Engineer, Business Intelligence Analyst.

> **Snapshot discrepancy:** the checked-in export `data/processed/careers.json` contains only **5** careers while the seed script now defines **18**. The export is stale and is regenerated by `python -m scripts.export_catalogue`. See [§31](#31-known-limitations).

### 7.2 Career requirements

`career_skills` joins a career to a skill and carries the two scoring fields:

| Field | Meaning |
|---|---|
| `importance` | How much this skill matters for the career (the weight) |
| `target_proficiency` | The proficiency the career expects, on the **0–1** scale |

### 7.3 Career matching and ranking

Career *matching* is not a separate model — it is gap analysis run against a chosen career. For each career the system compares evidence-derived proficiency against every requirement, then derives readiness, bucket labels, a prioritised gap list, and a ranked resource list. The frontend requests gap analysis per career to display a fit gauge, which is why browsing careers issues one request per career examined.

### 7.4 Prerequisites

`skill_prerequisites` is a self-referencing many-to-many between skills (`skill_id` → `prerequisite_skill_id`, with a `weight`). These edges make the learning path prerequisite-aware rather than a flat to-do list. The seed defines **14** prerequisite relationships.

### 7.5 Data flow: student skills → requirements → gap → readiness

```
student_skills (proficiency 0–100, evidence-derived)
        │
        │  gap_analysis_service
        ▼
career_skills requirements for the selected career
   (importance, target_proficiency 0–1)
        │
        │  algorithms.skill_gap.analyze()
        │  normalises observed 0–100 → 0–1, then buckets
        ▼
gap rows {skill_id, proficiency, target_proficiency, importance, bucket}
        │
        ├─► algorithms.readiness.score()      → weighted % of requirements met → 0–100
        ├─► algorithms.readiness.status()     → ready / developing / early_stage / not_enough_evidence
        ├─► algorithms.recommendation.rank()  → resources by weighted deficit coverage
        └─► algorithms.learning_path.plan()   → unmet skills, prerequisite-first
```

### 7.6 What-if analysis

`what_if_service.simulate()` re-runs the same gap and readiness functions over a **copy** of the gaps with hypothetical proficiencies substituted. It rejects skill IDs the career does not require and values outside `[0, 1]`, and it never persists. Because it reuses the production scoring functions, the simulated score is exactly what the student would really achieve.

## 8. Skill System

### 8.1 Catalog and categories

`skills` holds `id`, `name` (unique), `category`, `aliases`, `description`. The seed defines **56 skills** across **8 categories**:

| Category | Example skills |
|---|---|
| Programming | Python, Java, JavaScript, TypeScript, C++, SQL, Bash, Git |
| Web Development | HTML, CSS, React, Node.js, FastAPI, REST APIs, GraphQL, Authentication |
| Data | Data Structures, Algorithms, Pandas, NumPy, Excel, Data Visualization, ETL, Data Modeling, Statistics |
| Machine Learning | Machine Learning, Deep Learning, NLP, Computer Vision, Scikit-learn, TensorFlow, PyTorch, MLOps |
| Databases | PostgreSQL, MySQL, MongoDB, Redis, Neo4j, Database Design |
| Cloud & DevOps | Docker, Kubernetes, AWS, CI/CD, Linux, Terraform |
| Software Engineering | System Design, Testing, Object-Oriented Programming, Design Patterns, Agile, Debugging |
| Security | Cybersecurity, Network Security, Cryptography, OWASP, Incident Response |

### 8.2 Normalisation

`normalizer.normalize()` applies a strict three-stage cascade, **always in this order**:

| Stage | Match type | Confidence |
|---|---|---|
| Exact canonical name (case-folded) | `canonical` | 1.00 |
| Exact alias match | `alias` | 0.98 |
| Embedding cosine similarity ≥ 0.78 | `embedding` | similarity |
| No match | — | dropped |

The ordering matters: an exact alias always beats a fuzzy semantic match, so embeddings only help when exact matching has already failed.

### 8.3 Skill extraction

`extractor.extract_candidates()` finds canonical names **and aliases** in free text using word-boundary-anchored, case-insensitive regex, preserving document offsets. `phrase_windows()` additionally splits text on `, ; • |` and newlines into short phrases — offered only to the embedding stage, letting a phrase like "built dashboards in Power BI" match semantically without regex false positives.

`matcher.match_text()` emits **one highest-confidence candidate per canonical skill**, sorted by descending confidence, so the review list contains no duplicates.

### 8.4 Student skill state

`student_skills` stores the per-student state of a skill:

| Column | Range | Source |
|---|---|---|
| `proficiency` | 0–100 | Evidence-weighted (`algorithms.proficiency.score`) or self-declared |
| `confidence` | 0–100 | Evidence-diversity score (`algorithms.confidence.score`) |
| `freshness` | 0–1 | Exponential time decay (`algorithms.freshness.score`, 365-day half-life) |
| `status` | enum | e.g. `claimed` vs `evidence_supported` |

### 8.5 Skill relationships

Two distinct relationships exist and are not interchangeable: `career_skills` (career ↔ skill, with weight and target) models *job demand*; `skill_prerequisites` (skill ↔ skill, with weight) models *learning order*. Different algorithms consume each.

---

## 9. Skill Gap Analysis

### 9.1 How a gap is computed

For a chosen career, every `career_skills` requirement is compared with the student's evidence-derived proficiency:

1. Observed proficiency (0–100) is normalised to 0–1: `proficiency = min(100, raw) / 100`.
2. That value is compared against the career's `target_proficiency` (already 0–1).
3. The ratio determines a bucket.

### 9.2 Bucketing (`algorithms.skill_gap.bucket`)

| Bucket | Condition | Meaning | UI tone |
|---|---|---|---|
| `missing` | observed == 0 | No evidence at all | critical |
| `weak` | ratio < 0.5 | Far below target | high |
| `moderate` | ratio < 0.85 | Approaching target | medium |
| `strong` | ratio ≥ 0.85 | At or near target | met |

Ratio is `observed / target`; a target of 0 is treated as fully satisfied (ratio 1.0).

### 9.3 Prioritisation

There is no separate priority algorithm for gaps. Priority is derived arithmetically wherever needed, always as:

```
deficit  = max(0, target_proficiency − proficiency)
priority = deficit × importance
```

A missing high-importance skill therefore outranks a nearly-complete low-importance one. The frontend's Critical / High / Medium / Met grouping is a presentation mapping of the bucket, not a separate scoring model.

### 9.4 Presentation

Each gap row carries `skill_id`, skill identity, observed `proficiency`, `target_proficiency`, `importance`, and `bucket`. The UI renders these as cards with a bucket badge, the observed-vs-target comparison, and actions to view the skill or follow the learning path.

## 10. Readiness System

### 10.1 The scoring formula

`algorithms/readiness.py` is a **weighted coverage calculation**, not a model:

```
for each requirement:
    target      = max(0, target_proficiency)
    weight      = max(0, importance)
    proficiency = clamp(proficiency, 0, 1)
    earned     += weight × (1.0 if target == 0 else min(1, proficiency / target))

readiness = 100 × earned / Σ weight
```

A requirement is fully earned when the student reaches its target; partial proficiency earns proportional credit. Skills weighted `0` are excluded from the denominator.

### 10.2 Status thresholds

| Status | Condition |
|---|---|
| `not_enough_evidence` | The student has no `student_skills` rows at all |
| `ready` | score ≥ 80 |
| `developing` | 50 ≤ score < 80 |
| `early_stage` | score < 50 |

### 10.3 Deterministic, not learned

**This is explicitly rule-based arithmetic.** There is no trained model, no fitted coefficient, no gradient, and no learned ranking anywhere in the readiness path. The only "tuning" is a documented constant table in `algorithms/proficiency.py`, whose own comment says the constants should be adjusted from evaluation data. Readiness is reproducible: identical inputs always yield an identical score, and every contributing term is inspectable.

### 10.4 No target career

If `target_career_id` is null, readiness returns `{"score": 0.0, "status": "not_enough_evidence", "gaps": []}` rather than guessing a career.

---

## 11. Recommendation Engine

### 11.1 Inputs

- The student's gap rows (per-skill `deficit` and `importance`).
- The `learning_resources` catalogue and each resource's `resource_skills` links.

### 11.2 Ranking

`algorithms/recommendation.rank()` scores each resource by how much of the student's weighted unmet demand it covers:

```
unmet[skill_id] = deficit × importance        (only where deficit > 0 and importance > 0)
denominator     = Σ unmet.values()
relevance(r)    = Σ unmet[s] for s in (r.skill_ids ∩ unmet) / denominator
```

Resources covering none of the unmet skills are dropped. The rest are sorted by `(-relevance, title.casefold(), id)` — relevance first, with **deterministic tie-breaking** so identical inputs always produce identical ordering. `limit` defaults to 10.

### 11.3 What is *not* in the recommendation engine

No collaborative filtering, no content-based model, no popularity prior, and no learning from user behaviour. Ranking is pure weighted-set-coverage arithmetic over the catalogue.

### 11.4 Where AI participates

Recommendations are **fully deterministic**. Embeddings and the LLM are not involved in ranking. AI can contribute only earlier in the chain — mapping free résumé text onto catalogue skills.

---

## 12. Learning Paths

`algorithms/learning_path.plan()` turns gaps into an ordered study plan.

### 12.1 Priority

Unmet skills receive `priority = deficit × importance`, identical to the gap prioritisation rule.

### 12.2 Ordering

A Kahn-style topological sort restricted to the prerequisite subgraph induced by the unmet skills:

1. Edges are built only between skills that are **both** unmet — a prerequisite the student already has imposes no constraint.
2. Skills with no unmet prerequisites remaining are emitted, highest priority first (ties broken by ascending id for determinism).
3. If a cycle prevents progress, the highest-priority remaining skill is emitted to break the cycle rather than failing. **A malformed prerequisite cycle therefore degrades the ordering but never raises an error.**

The result is a prerequisite-first sequence: fundamentals before the skills that depend on them. `limit` defaults to 30.

### 12.3 Per-step content

Each step carries the full gap row plus its computed `priority`, so the UI can show the skill name, category, bucket, target, and the recommended resources for that skill.

### 12.4 Progress

`learning_progress` tracks `not_started` / `in_progress` / `completed` per (student, resource). Progress does **not** automatically recompute proficiency — it is tracked state surfaced in the UI, while skill scoring remains evidence-driven.

## 13. AI / LLM Features

This section separates what is **actually reachable from a running EduGraph instance** from what is scaffolding.

### 13.1 What is active in production code

| Component | Status | Role |
|---|---|---|
| `ai/skill_extraction/extractor.py` | **Active** | Regex candidate extraction over canonical names and aliases; phrase windowing. |
| `ai/skill_extraction/normalizer.py` | **Active** | Three-stage canonical → alias → embedding cascade. |
| `ai/skill_extraction/matcher.py` | **Active** | Called by `POST /api/skills/extract`; deduplicates to one candidate per skill. |
| `ai/embeddings/embedding_service.py` | **Active but optional** | Lazy MiniLM wrapper, reached only through the matcher. |

The active pipeline is therefore: **regex extraction → exact/alias normalisation → optional embedding fallback.** It is a hybrid, and its deterministic half is the default.

### 13.2 What is present but NOT wired in

| Component | Status | Evidence |
|---|---|---|
| `ai/llm/client.py` (`LLMClient`) | **Not called by any runtime code** | A repository-wide search for `LLMClient` / `from app.ai.llm` returns only the class definition — no importing module. |
| `ai/llm/parser.py` (`parse_skill_candidates`) | **Not called by any runtime code** | No importer found. |
| `ai/skill_extraction/prompts.py` (`SYSTEM_PROMPT`, `extraction_prompt`) | **Not called by any runtime code** | No importer found. |

These three modules are complete, working scaffolding — a minimal OpenAI-compatible chat client (`gpt-4o-mini` default, temperature 0), a tolerant JSON parser that strips code fences and validates the `skills` array shape, and a prompt instructing the model to extract only explicitly evidenced skills. They are ready to be wired in, but **no EduGraph feature currently invokes an LLM.** Setting `LLM_API_KEY` changes nothing at runtime.

### 13.3 How embeddings degrade

`EmbeddingService` imports `sentence_transformers` **lazily inside `_load()`**, so the API remains usable when the dependency or model download is unavailable — a failure surfaces only when a semantic match is attempted, and the surrounding path tolerates it. `sentence-transformers>=3.0,<4.0` is nonetheless a declared runtime dependency, and `all-MiniLM-L6-v2` downloads on first semantic use. Embeddings are consulted **only after** canonical and alias matching have failed.

### 13.4 Where AI is definitively NOT used

Career matching, gap analysis, readiness scoring, recommendation ranking, learning-path ordering, what-if simulation, and curriculum-gap analysis are **100% deterministic**. No model output influences any number the student sees in those features.

---

## 14. Machine Learning

### 14.1 Honest summary

**The production application contains no trained machine-learning models.** `ml/models/` contains only a `.gitkeep`. There is no training script, no fitted artifact, no model registry, and no inference of a learned model anywhere in the serving path.

| Category | Present? | Detail |
|---|---|---|
| Trained ML models in production | ❌ No | `ml/models/` is empty |
| Training pipeline | ❌ No | No training code in the repository |
| Learned coefficients | ❌ No | All weights are documented constants in source |
| Deterministic algorithms | ✅ Yes | `app/algorithms/` — 7 modules, unit-tested |
| Statistical methods | ⚠️ Minimal | Exponential time-decay for evidence freshness; weighted aggregation |
| LLM usage | ❌ Not wired | Client/parser/prompts exist but are never called |
| Embeddings | ✅ Optional | MiniLM, lazy-loaded, fallback-only |
| Evaluation metrics | ✅ Yes | `ml/evaluation/` — precision/recall, precision@k, MRR, nDCG, coverage |
| Notebooks | ✅ Yes | 3 notebooks under `ml/notebooks/` |

### 14.2 Evaluation assets

`ml/evaluation/` contains genuinely usable ranking metrics — `precision_at_k`, `recall_at_k`, `reciprocal_rank`, `ndcg_at_k`, `catalog_coverage` for recommendations, plus extraction precision/recall/F1 and learning-path metrics. These are real, reusable implementations, and the notebooks exercise the same algorithm modules the API serves.

`docs/reports/evaluation-results.md` reports skill-extraction precision/recall/F1 of 1.00 over a hand-labelled set of three résumé sentences covering 8 target skills. The report itself states these are **regression checks, not research-quality evaluation**, and that semantic matching is excluded. That framing is accurate and should be preserved.

## 15. Graph / Neo4j

### 15.1 Why a graph database

Career readiness is fundamentally a traversal problem: *"what must I learn first before this target skill is reachable?"* Answering that with relational SQL means recursive CTEs over a self-referencing table. Neo4j expresses multi-hop prerequisite chains as first-class path queries, which is why it is in the architecture.

### 15.2 Neo4j as a derived projection

`neo4j/schema.cypher` states the governing rule explicitly:

> *Neo4j is a derived projection of PostgreSQL. Do not write user-owned state here; graph sync rebuilds these nodes and relationships from Postgres events.*

PostgreSQL is authoritative. Neo4j can be deleted and rebuilt at any time.

### 15.3 Node labels and relationships

Node labels: `Student`, `Skill`, `Course`, `Subject`, `Project`, `Certification`, `Internship`, `Career`, `University`, `LearningResource`, plus `Job` and `Industry` explicitly marked *post-MVP*.

| Relationship | Properties |
|---|---|
| `(:Student)-[:HAS_SKILL]->(:Skill)` | `proficiency`, `confidence`, `freshness` |
| `(:Student)-[:COMPLETED]->(:Course)` | `completed_at`, `grade` |
| `(:Student)-[:WORKED_ON]->(:Project)` | `role`, `duration_months` |
| `(:Student)-[:HAS_CERTIFICATION]->(:Certification)` | `issued_at` |
| `(:Student)-[:HAS_EXPERIENCE]->(:Internship)` | `duration_months` |
| `(:Project)-[:DEMONSTRATES]->(:Skill)` | `weight` |
| `(:Course)-[:TEACHES]->(:Skill)` | `weight` |
| `(:LearningResource)-[:TEACHES]->(:Skill)` | `weight` |
| `(:Subject)-[:COVERS]->(:Skill)` | `weight` |
| `(:Certification)-[:VALIDATES]->(:Skill)` | `weight` |
| `(:Skill)-[:PREREQUISITE_FOR]->(:Skill)` | `weight` |
| `(:Career)-[:REQUIRES]->(:Skill)` | `importance`, `target_proficiency` |

### 15.4 Implemented Cypher (`app/graph/graph_queries.py`)

| Query | Purpose |
|---|---|
| `MISSING_PREREQUISITES` | Variable-length `PREREQUISITE_FOR*1..` traversal from a target skill, filtered to prerequisites the student does **not** have, with hop distance |
| `SHORTEST_PREREQUISITE_PATH` | `shortestPath(...)` bounded to 20 hops, returning the node sequence as a learning path |
| `STUDENT_GRAPH` | Builds a nodes/edges payload across Student, Skill, prerequisite, and Career |

### 15.5 Backend interaction and graceful degradation

`neo4j_client.py` wraps the driver; any failure raises `GraphUnavailable`. Degradation is handled at three levels:

- **Read paths** — the graph route catches `GraphUnavailable`, logs a warning, and returns `{"nodes": [], "edges": []}` rather than a 500.
- **Sync paths** — `graph_builder` catches the exception, logs `Student graph sync skipped: …` / `Reference graph sync skipped: …`, and returns `False`.
- **Startup** — `initialize_schema()` runs at boot; if Neo4j is down, `initialize_application()` skips the projection and the app serves normally.

**Verified behaviour:** with Neo4j absent the application boots and logs the skip message, and `/graph/*` returns empty payloads. Core features never require Neo4j.

> **Not verified in the current repository:** the Neo4j container, the `neo4j/` Cypher files, `seed_neo4j.py`, and live graph queries have never been executed, because no Docker daemon was available in the development environment. The graceful-degradation paths are verified and graph code is unit-tested, but populated-graph behaviour is unproven at runtime.

## 16. PostgreSQL Database

### 16.1 Why PostgreSQL

PostgreSQL 16 is the system of record: relational integrity suits the domain (a skill relates to a career through a weighted join; a student owns exactly one profile), transactions protect multi-table writes such as the upload pipeline, and it is operationally conventional.

### 16.2 The 26 tables

| Group | Tables |
|---|---|
| **Identity** | `users`, `student_profiles`, `classrooms`, `teacher_notes`, `audit_logs` |
| **Catalogue** | `skills`, `career_roles`, `career_skills`, `skill_prerequisites` |
| **Learning content** | `learning_resources`, `resource_skills`, `courses`, `course_skills`, `curriculum_subjects`, `curriculum_skills` |
| **Student evidence** | `student_skills`, `skill_evidence`, `learning_progress`, `education`, `academic_records`, `internships`, `projects`, `certifications` |
| **Documents** | `documents`, `document_processing_jobs` |
| **Other** | `recommendations` |

### 16.3 Core relationships

```
users ──1:1── student_profiles ──N:1── classrooms ──N:1── users (teacher_user_id)
                 │
                 ├──N:1── career_roles (target_career_id)
                 ├──1:N── student_skills ──N:1── skills
                 ├──1:N── skill_evidence ──N:1── skills
                 ├──1:N── learning_progress ──N:1── learning_resources
                 ├──1:N── documents ──1:N── document_processing_jobs
                 ├──1:N── education ──1:N── academic_records
                 ├──1:N── internships | projects | certifications
                 └──1:N── teacher_notes (teacher_id → users)

career_roles        ──N:M── skills  via career_skills (importance, target_proficiency)
skills              ──N:M── skills  via skill_prerequisites (weight)
learning_resources  ──N:M── skills  via resource_skills
courses / curriculum_subjects ──N:M── skills via course_skills / curriculum_skills
```

### 16.4 Authentication-related data

`users` stores `email`, `password_hash` (bcrypt, cost 12), `full_name`, `is_active`, and `role`. There is no refresh-token table, no revocation list, and no session table — the JWT is self-contained. `audit_logs` (`user_id`, `action`, `entity_type`, `entity_id`, `metadata_json`, `created_at`) exists in the schema; its write-coverage was not confirmed during this documentation pass.

### 16.5 Integrity

Foreign keys are declared on every relationship column and indexed. Uniqueness is enforced on `users.email`, `skills.name`, `career_roles.name`, and `student_profiles.user_id`. Alembic migrations `0001_initial_schema` and `0002_roles_and_classrooms` build the schema; on SQLite the app additionally runs `Base.metadata.create_all` at startup, while PostgreSQL relies on migrations.

---

## 17. Database Architecture

### 17.1 Why two databases

| Concern | PostgreSQL | Neo4j |
|---|---|---|
| Role | Authoritative system of record | Derived, read-optimised projection |
| Data shape | Normalised relational rows | Nodes and typed relationships |
| Strong at | Transactions, FK integrity, aggregation, CRUD | Multi-hop path traversal |
| Owns | Users, profiles, evidence, progress, catalogue | Student↔Skill↔Career↔Prerequisite paths |
| If lost | Unrecoverable | **Rebuildable** from PostgreSQL |
| Required? | Yes | No — fully optional |

### 17.2 Which data lives where

**PostgreSQL owns everything.** Neo4j holds only what the graph queries traverse: `Student`, `Skill`, `Career`, and the `HAS_SKILL` / `PREREQUISITE_FOR` / `REQUIRES` relationships, plus the other labels declared in the schema file as the projection widens. No user-owned state is written to Neo4j.

### 17.3 The practical consequence

Because Neo4j is optional and derived, the product works fully without it: prerequisite ordering is computed in Python by `algorithms/learning_path.plan()` — a topological sort over the same prerequisite rows — so the learning-path feature does not depend on the graph database at all. Neo4j adds graph-shaped exploration and query expressiveness, not core functionality.

## 18. API Architecture

The API is mounted at `settings.api_prefix` (default `/api`) from 16 routers aggregated in `app/api/router.py`. **Verified totals: 39 paths / 50 operations**, plus `GET /health` outside the prefix. Interactive docs are at `/docs` and `/openapi.json`.

### 18.1 Authentication

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| POST | `/api/auth/register` | Create a student account and queue email verification; no session | Public |
| POST | `/api/auth/verify-email` | Consume a single-use email verification link | Public |
| POST | `/api/auth/resend-verification` | Request a verification link with uniform response and throttling | Public |
| POST | `/api/auth/login` | Authenticate verified students; returns a JWT | Public |
| GET | `/api/auth/me` | Current user identity + persisted role | Any authenticated |

### 18.2 Profile and student records

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| GET | `/api/profile` | Read own profile | student |
| PUT | `/api/profile` | Update own profile (incl. `target_career_id`) | student |
| GET | `/api/profile/ping` | Lightweight connectivity probe | student |
| GET/POST | `/api/profile/education` | List / create education records | student |
| PUT/DELETE | `/api/profile/education/{resource_id}` | Update / delete an education record | student |
| GET/POST | `/api/profile/internships` | List / create internships | student |
| PUT/DELETE | `/api/profile/internships/{resource_id}` | Update / delete an internship | student |
| GET/POST | `/api/profile/projects` | List / create projects | student |
| PUT/DELETE | `/api/profile/projects/{resource_id}` | Update / delete a project | student |
| GET/POST | `/api/profile/certifications` | List / create certifications | student |
| PUT/DELETE | `/api/profile/certifications/{resource_id}` | Update / delete a certification | student |

### 18.3 Documents and skills

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| POST | `/api/documents/upload` | Upload a résumé; creates a processing job | student |
| GET | `/api/documents` | List the student's documents and job status | student |
| GET | `/api/skills` | List the student's skills with scores | student |
| POST | `/api/skills/extract` | Extract skill candidates from the latest completed job (**not persisted**) | student |
| POST | `/api/skills/commit` | Persist student-approved skill entries | student |
| GET | `/api/skills/{skill_id}` | Read one catalogue skill | student |

### 18.4 Careers and analysis

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| GET | `/api/careers` | List careers (`limit`, `offset`) | student |
| GET | `/api/careers/{career_id}` | Read one career with requirements | student |
| POST | `/api/gap-analysis` | Gap analysis for a chosen career | student |
| GET | `/api/readiness` | Readiness score, status, and gaps | student |
| GET | `/api/recommendations` | Ranked learning resources | student |
| GET | `/api/learning-path` | Prerequisite-ordered learning path | student |
| GET | `/api/curriculum-gap` | Curriculum coverage gaps | student |
| POST | `/api/what-if` | Non-persistent readiness simulation | student |

### 18.5 Progress, graph, health

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| GET | `/api/progress` | List the student's learning progress | student |
| POST | `/api/progress` | Create a progress record | student |
| PUT | `/api/progress/{progress_id}` | Update progress status | student |
| GET | `/api/graph/skills` | Skill graph projection | student |
| GET | `/api/graph/student/{student_id}` | Student subgraph; empty unless the caller owns that student | student |
| GET | `/health` | `{"status": "ok"}`; Compose healthcheck + frontend status pill | Public |

### 18.6 Teacher

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| GET | `/api/teacher/classrooms` | Classrooms assigned to the caller | teacher |
| GET | `/api/teacher/students` | Roster of students in those classrooms | teacher |
| GET | `/api/teacher/students/{student_id}` | Student detail; `404` if not enrolled in the caller's classroom | teacher |
| GET | `/api/teacher/students/{student_id}/notes` | Notes for an authorised student | teacher |
| POST | `/api/teacher/students/{student_id}/notes` | Add a note; same ownership check | teacher |

### 18.7 Admin

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| GET | `/api/admin/analytics/overview` | Totals + career distribution | placement_admin |
| GET | `/api/admin/analytics/careers` | Per-career aggregate skill demand | placement_admin |
| GET | `/api/admin/analytics/classrooms` | Classroom size aggregates | placement_admin |

### 18.8 Error contract

HTTP exceptions render as `{"detail": ..., "error_code": ...}`; validation failures add an `errors` array:

```json
{"detail": "Request validation failed", "error_code": "VALIDATION_ERROR", "errors": [...]}
```

## 19. Authentication

### 19.1 Registration and login

`POST /api/auth/register` validates with Pydantic (`EmailStr`, password 8–72 bytes, non-empty name), rejects duplicates with `409`, and creates a `users` row with `role='student'`, a linked `student_profiles` row, a SHA-256 token digest, and an email-verification outbox event atomically. The token is never returned by the API or stored in plaintext; the worker derives the email link in memory from a random event nonce and the configured JWT secret. `POST /api/auth/verify-email` atomically consumes a non-expired token and sets `users.email_verified_at`. Resend replaces any prior unconsumed token and returns the same public response for unknown, verified, and unverified addresses. `POST /api/auth/login` verifies the bcrypt hash and returns a signed JWT only for verified students (teachers/admins are unaffected). Passwords are hashed with **bcrypt at cost 12**, with an explicit 72-byte UTF-8 guard. Incorrect credentials return `INVALID_CREDENTIALS`; valid credentials for an unverified student return `EMAIL_NOT_VERIFIED` without issuing a token.

### 19.2 Token

| Property | Value |
|---|---|
| Algorithm | HS256 (`python-jose`) |
| Expiry | 60 minutes (`access_token_minutes`) |
| Claims | `sub` (user id), `role`, `exp` |
| Storage (client) | `localStorage` |

`decode_access_token()` validates signature and expiry, and additionally rejects a `sub` that is missing, non-numeric, or ≤ 0.

### 19.3 Per-request authentication

`get_current_user` decodes the token, loads the `User` row, and rejects with `401` if the user is missing **or inactive** — so deactivating an account invalidates its tokens immediately, even though the token itself remains cryptographically valid. It also rejects every student request with `403 EMAIL_NOT_VERIFIED` until the persisted verification timestamp exists, including requests bearing JWTs issued before verification enforcement. Persisted roles keep teacher and admin accounts outside the student-only gate.

### 19.4 Logout and 401 behaviour

Logout is client-side: `AuthContext` clears the stored token and user state. The frontend registers an unauthorized handler in `services/api.js`; any `401` from a non-credential request clears the session and returns the user to the landing/sign-in screen. Login and register `401`s are excluded so a wrong password cannot trigger a logout loop.

**There is no server-side token revocation and no refresh token.** A token stays valid until expiry; the 60-minute window is the only bound. This is an accepted trade-off of stateless JWT, recorded in `DECISIONS.md`.

### 19.5 Production considerations

| Concern | Status |
|---|---|
| Secret management | `JWT_SECRET` from the environment; `.env` is gitignored |
| Placeholder detection | `jwt_secret_problem()` rejects known placeholders, empty values, and secrets < 32 chars |
| Startup behaviour | Fails closed when `APP_ENV=production`; warns once otherwise |
| Secret generation | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| Token storage | `localStorage` — **trade-off**: simple and CSRF-free, but exposed to XSS. HTTP-only cookies are the hardening path |
| Revocation | Not implemented |

## 20. Authorization & Security

### 20.1 RBAC

`require_role(role)` builds a FastAPI dependency that loads the authenticated user and compares `user.role` to the required role, returning `403` on mismatch. The comparison is against the **persisted database value**, never the JWT's `role` claim — so a hand-edited token claiming `placement_admin` still fails. This is covered by an explicit test.

### 20.2 IDOR protection

No student-facing endpoint accepts a client-supplied student identity. Profile, skills, progress, documents, readiness, recommendations, learning path, curriculum gap, and what-if all derive the `student_profiles` row from the authenticated `user_id`. Where an id does appear in a URL, ownership is verified first:

| Endpoint | Protection | Result on violation |
|---|---|---|
| `/api/graph/student/{student_id}` | Owner check against the token | `200` with an **empty** graph |
| `/api/teacher/students/{student_id}` | Classroom-ownership check | `404` |
| `POST /api/teacher/students/{student_id}/notes` | Same check before write | `404` |
| `/api/profile/*/{resource_id}` | Resource scoped to the caller's profile | `404` |

`404` (rather than `403`) is used for teacher cross-classroom access so the response does not confirm that the student exists. The graph endpoint returns an empty payload instead of an error — safe, but slightly less informative.

### 20.3 Role isolation

Cross-role calls return `403`: student → teacher/admin, teacher → admin, and any non-admin → admin analytics. Admin endpoints are aggregate-only by design, so even a valid admin token cannot read an individual student.

### 20.4 Validation and injection safety

Pydantic validates every request body and path parameter; uploads are validated for type and size (`max_upload_bytes`, default 10 MB) before being written. All database access goes through SQLAlchemy's parameterised query layer — **no raw or f-string SQL was found**. Secrets are never logged, and authentication errors do not distinguish "unknown user" from "wrong password".

### 20.5 Rate limiting

`app/core/rate_limit.py` implements a stdlib-only sliding-window limiter keyed by client IP, applied to **failed** login attempts: default **5 failures per 900 seconds**, returning `429` with `RATE_LIMITED` and a `Retry-After` header. A successful login resets the counter. It uses only `time` + `threading` — no Redis, no new dependency.

> **Limitation (documented in the module docstring):** state is in-process. This matches the single-uvicorn-process setup the project ships with, but a **multi-worker or multi-instance deployment would need shared storage** such as Redis, or the limit becomes per-process and therefore weaker.

### 20.6 Expired-token handling

Expired tokens are rejected at decode with `401` (`INVALID_TOKEN`). `tests/integration/test_expired_token.py` covers this explicitly, and the frontend's unauthorized handler turns it into a clean logout.

### 20.7 JWT secret protection

`validate_jwt_secret()` runs in the FastAPI lifespan at startup: `APP_ENV=production` plus a placeholder/empty/short secret **raises and refuses to boot**; otherwise it logs a single warning and continues, so development and tests keep working. Covered by 6 unit tests in `tests/unit/test_jwt_secret_guard.py`.

### 20.8 CORS and security headers

**CORS is not configured.** No `CORSMiddleware` is mounted. This is safe for the shipped topology because the browser talks to the same origin through the Vite proxy or the Compose frontend service, so no cross-origin request is ever made.

> **Not implemented:** security headers (`Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`). For a static SPA these are best applied at the reverse proxy.

### 20.9 Summary

**Implemented:** JWT auth with bcrypt · per-request DB-backed RBAC · IDOR protection by identity derivation and ownership checks · role isolation with 403/404 · Pydantic validation · parameterised SQL · upload validation · login rate limiting · expired-token rejection · JWT-secret startup guard · uniform auth errors · inactive-account rejection · gitignored secrets.

**Recommended future hardening:** HTTP-only cookie tokens with CSRF protection · shared-store rate limiting for multi-instance deployments · explicit CORS policy if a split-origin deployment is needed · security headers at the proxy · refresh-token rotation and revocation · structured audit logging.

## 21. Frontend Architecture

### 21.1 Structure

```
frontend/src/
├── main.jsx                  Entry: mounts <App/>, imports the global stylesheet
├── App.jsx                   Shell, data loading, section routing, page rendering
├── context/
│   ├── AuthContext.jsx       Session state, login/register/logout, 401 handler wiring
│   └── StudentContext.jsx    Student-scoped shared state
├── hooks/                    useAuth.js, useSkills.js
├── services/                 One module per API domain
│   ├── api.js                Base fetch wrapper: auth header, error envelope, 401 hook
│   └── authApi · profileApi · skillApi · careerApi · learningApi
│       · recommendationApi · graphApi
├── components/
│   ├── layout/               TopNav.jsx, Footer.jsx
│   ├── dashboard/            ReadinessCard, SkillGapCard, RecommendationCard,
│   │                         TopSkillGaps, SkillAreasCard, RecentActivity,
│   │                         AiCoachBanner, DashboardShortcuts
│   ├── skills/               SkillCard, SkillGraph, EvidenceList
│   ├── career/               CareerCard, CareerRequirements, CareerSelector
│   ├── learning/             LearningPath, LearningStep, ProgressTracker
│   ├── whatif/               WhatIfSimulator, SimulationResult
│   ├── common/               Gauge, Modal
│   └── landing/              LandingPage (logged-out marketing surface)
├── utils/                    formatters.js, validators.js
└── styles/index.css          Single global stylesheet (~2,300 lines, plain CSS)
```

### 21.2 Build and tooling

| Aspect | Detail |
|---|---|
| Framework | React 18, plain JSX — the project is **not** TypeScript |
| Bundler | Vite 8 (`vite.config.js`) |
| Styling | **Plain CSS**, one global stylesheet with design tokens (`--teal`, `--navy`, `--sp-*`, `--r-*`, `--shadow-*`). No Tailwind, PostCSS, CSS-in-JS, or UI framework |
| Linting | ESLint 9 flat config with `eslint-plugin-react-hooks`; `npm run lint` |
| Dev proxy | `/api` → backend (`VITE_PROXY_TARGET`), keeping the browser same-origin |
| Scripts | `npm run dev`, `npm run build`, `npm run preview`, `npm run lint` |

### 21.3 Routing and navigation

**There is no URL router.** No react-router, no hash routing, no `history.pushState`. The current section is internal React state in `App.jsx`, driven by a `ROUTES` id → section-name map plus `SECTIONS_FOR_ROLE` allowlists and `HOME_FOR_ROLE` defaults. Navigating outside a role's allowlist clamps to that role's home.

Consequences: no bookmarkable or deep-linkable URLs, and an unknown path simply serves the SPA root. This is a deliberate simplicity choice consistent with the session-gated single-page design, but it is a genuine gap versus a conventional multi-route application.

### 21.4 State and data flow

`App.jsx` owns most data loading: on mount and on section change it calls the relevant service modules in parallel with `Promise.allSettled`, so a single failing endpoint degrades one card instead of blanking the page. Auth state lives in `AuthContext`, and the top navigation reads the display name from `GET /api/auth/me`.

Loading, empty, and error states are rendered explicitly. The UI never fabricates data: when a request fails or returns nothing, the panel shows an empty or error state rather than placeholder values.

---

## 22. Backend Architecture

```
backend/app/
├── main.py            App factory, lifespan, exception handlers, /health
├── config.py          Pydantic Settings, JWT-secret validation
├── database.py        Engine, SessionLocal, Base, get_db
├── dependencies.py    get_current_user, require_role
├── core/              security (JWT+bcrypt), exceptions, logging, rate_limit
├── api/
│   ├── router.py      Aggregates all 16 routers under the /api prefix
│   └── routes/        16 route modules
├── schemas/           Pydantic request/response models
├── models/            26 SQLAlchemy ORM models
├── services/          Business logic and database access
├── algorithms/        7 pure deterministic scoring modules
├── ai/                embeddings, llm, skill_extraction
├── graph/             neo4j_client, graph_builder, graph_queries, graph_algorithms
└── utils/             file_parser, text_cleaner, validators, helpers
```

### 22.1 Request lifecycle

```
request → dependency injection (get_current_user / require_role)
       → route handler parses and validates input (Pydantic schemas)
       → service function performs business logic
       → algorithm modules compute any scores (pure functions)
       → ORM queries read/write PostgreSQL (parameterised)
       → Pydantic response schema serialises the result → JSON
```

Cross-cutting concerns are centralised: `app/core/exceptions.py` provides typed error constructors, `app/main.py` registers handlers rendering the `{detail, error_code}` envelope for both `HTTPException` and `RequestValidationError`, and `app/core/logging.py` configures logging at startup.

### 22.2 Configuration

`app/config.py` defines a `Settings` class (Pydantic Settings) reading the environment and a local `.env`. Key values: `database_url`, `jwt_secret`, `jwt_algorithm`, `access_token_minutes`, Neo4j connection settings, `upload_dir`, `max_upload_bytes`, and the two login rate-limit knobs. `DATABASE_URL` selects the database; SQLite additionally triggers `Base.metadata.create_all` at startup, while PostgreSQL relies on Alembic migrations.

## 23. Data Flows

### 23.1 Student login

```
Browser → POST /api/auth/login {email, password}
       → rate limiter checks the IP failure count → 429 if over the limit
       → bcrypt verification → 401 INVALID_CREDENTIALS on failure
       → JWT minted (sub, role, exp = +60min)
       → token stored in localStorage
       → GET /api/auth/me → display name in TopNav
       → App.jsx loads role-scoped sections
```

### 23.2 Résumé → skill extraction → commit

```
POST /api/documents/upload (multipart)
  → validate_upload (type + size) → file written under a UUID storage key
  → Document + DocumentProcessingJob created
  → synchronous process_job: PyMuPDF/python-docx extraction → clean_text
  → job.status = 'completed', extracted_text stored

POST /api/skills/extract
  → reads the latest completed job's text
  → matcher.match_text: regex over canonical names + aliases
      (+ phrase windows → optional MiniLM similarity ≥ 0.78)
  → one candidate per skill, sorted by confidence  → returned, NOT persisted

  ── student reviews in the UI ──

POST /api/skills/commit {approved entries}
  → student_skills rows written → visible in Skills, gaps, readiness
```

### 23.3 Gap analysis → readiness

```
POST /api/gap-analysis {career_id}
  → resolve student profile from the token (never from the request)
  → load career_skills requirements (importance, target_proficiency)
  → load student_skills proficiencies
  → skill_gap.analyze(): normalise 0–100 → 0–1, bucket each requirement
  → return gap rows

GET /api/readiness
  → same gap rows
  → readiness.score(): Σ weight × min(1, proficiency/target) ÷ Σ weight × 100
  → readiness.status(): ready / developing / early_stage / not_enough_evidence
```

### 23.4 Learning path and progress

```
GET /api/learning-path
  → gap rows + skill_prerequisites
  → learning_path.plan(): priority = deficit × importance;
    topological sort restricted to unmet skills; cycle-safe
  → prerequisite-ordered steps

GET/POST/PUT /api/progress
  → learning_progress rows per (student, resource)
  → surfaced as progress indicators and dashboard activity
```

### 23.5 What-if simulation

```
POST /api/what-if {skill_id: hypothetical_proficiency}
  → gap rows for the target career
  → validate: skill must be required by the career; value ∈ [0, 1]
  → copy gaps, substitute hypothetical proficiencies (never lower than current)
  → readiness.score() on the copy
  → current_score, simulated_score, delta, updated gaps  (nothing persisted)
```

### 23.6 Teacher viewing a student

```
GET /api/teacher/students/{student_id}
  → require_role("teacher") → 403 if not a teacher
  → ownership: is this student in a classroom whose teacher_user_id == caller?
  → no → 404
  → yes → profile + skills + readiness + gaps
```

### 23.7 Admin analytics

```
GET /api/admin/analytics/overview
  → require_role("placement_admin") → 403 otherwise
  → COUNT over users (by role) and classrooms; career distribution
  → aggregate counts only — no individual student records
```

### 23.8 Graph sync at startup

```
application startup
  → initialize_schema(): constraints + indexes from neo4j/*.cypher
  → if Neo4j reachable: sync_reference_graph(db) upserts
    Skill / Career / REQUIRES / PREREQUISITE_FOR
  → if not: log "Reference graph sync skipped: Neo4j is unavailable" and continue
```

## 24. Testing

### 24.1 Framework

**pytest** with FastAPI's `TestClient` is the only test framework in the project. `tests/conftest.py` provisions a disposable SQLite database and a temporary upload directory per session, so the suite never touches a real database or the developer's uploads folder.

### 24.2 Verified test inventory — 70 tests across 17 files

| File | Tests | Area |
|---|---|---|
| `contract/test_response_shapes.py` | 17 | Response schema contracts per endpoint |
| `contract/test_frontend_contract.py` | 3 | Frontend service calls ↔ live OpenAPI parity |
| `integration/test_role_access.py` | 9 | RBAC matrix, IDOR, forged-role rejection |
| `integration/test_expired_token.py` | 5 | Expired JWT → 401 |
| `unit/test_jwt_secret_guard.py` | 6 | Secret validation and startup behaviour |
| `unit/test_rate_limiter.py` | 6 | Sliding-window limiter |
| `unit/test_readiness.py` | 3 | Readiness scoring and status |
| `unit/test_recommendation.py` | 3 | Ranking, limits, deterministic ties |
| `unit/test_skill_extraction.py` | 2 | Normalisation, precision/recall |
| `integration/test_login_rate_limit.py` | 3 | 429 behaviour end-to-end |
| `browser/test_browser.py` | 4 | Student / teacher / admin journeys + 401 logout |
| `integration/test_pipeline.py` | 2 | Upload → extract → commit |
| `integration/test_auth.py` | 2 | Login and registration |
| `unit/test_skill_gap.py` | 1 | Gap bucketing |
| `unit/test_graph.py` | 2 | Graph helpers |
| `integration/test_profile.py` | 1 | Profile read/update |
| `integration/test_seed_database.py` | 1 | Seed completeness and idempotency |

The last recorded full run was **70 passed**.

### 24.3 Notable test design

- **Contract tests are bidirectional.** `test_frontend_contract.py` parses the real `frontend/src/services/*.js` call sites and asserts they exist in the live OpenAPI schema; the inverse test asserts the backend exposes no endpoint the frontend never uses. This is an unusual and genuinely useful guard against frontend/backend drift.
- **Role tests assert server behaviour, not UI.** They authenticate with real tokens and assert status codes and payload shapes across the role matrix, including a forged `role` claim that must still be rejected.
- **Browser tests skip gracefully.** `tests/browser/` drives real Firefox through the WebDriver HTTP API using only the standard library, and skips when geckodriver, the frontend, or the backend is unavailable — so CI without a browser degrades to skips rather than failures.

### 24.4 Other quality gates

| Gate | Command | Result |
|---|---|---|
| Backend lint | `ruff check .` | All checks passed |
| Frontend lint | `npm run lint` | 0 errors, 0 warnings |
| Frontend build | `npm run build` | Success, 49 modules |

### 24.5 Coverage gaps

There is **no frontend unit-test framework** (no Vitest/Jest/RTL) and **no Python coverage measurement** (`pytest-cov` is not configured). Coverage is therefore qualitative: critical paths are tested, but no percentage figure can be reported.

---

## 25. Docker / Deployment

### 25.1 Services

| Service | Image | Purpose |
|---|---|---|
| Neon PostgreSQL | Managed service | System of record; configured with the private `DATABASE_URL` |
| `backend` | built from `backend/Dockerfile` | FastAPI + uvicorn, `env_file: .env`, `/health` healthcheck |
| `frontend` | built from `frontend/Dockerfile` | Vite dev server proxying `/api` to `backend:8000`, anonymous `node_modules` volume |
| `neo4j` | `neo4j:5-community` | **Optional**, in the separate `docker-compose.neo4j.yml` overlay, `neo4j_data` volume |

Startup ordering is enforced with `depends_on: condition: service_healthy`: the frontend waits for a healthy backend. The backend connects to Neon using `DATABASE_URL`.

### 25.2 Environment variables

Configured through `.env` (gitignored) with `.env.example` as the template: Neon `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_MINUTES`, `APP_ENV`, `NEO4J_URI`/`NEO4J_USER`/`NEO4J_PASSWORD`, `UPLOAD_DIR`, `MAX_UPLOAD_BYTES`, `MAX_STORAGE_BYTES_PER_OWNER`, `LOGIN_RATE_LIMIT_*`, `UPLOAD_RATE_LIMIT_*`, and `VITE_PROXY_TARGET`. No secret is committed; `.env.example` contains placeholders.

### 25.3 Migrations and seeding

`scripts/setup.sh` brings the stack up, runs `alembic upgrade head`, and seeds. On PostgreSQL the schema comes from Alembic — the app does **not** call `create_all` for PostgreSQL, so migrations must run first. Seeding is idempotent: re-running produces no duplicates.

### 25.4 Verification status

> **Not verified in the current repository — environment limitation.** No Docker daemon (or podman) was available in the development environment used to write this documentation, and there is no passwordless `sudo` to install one. Consequently `docker compose up`, Neon connectivity, Alembic migrations against Neon, container healthchecks, container-to-container networking, and the Neo4j overlay have **never been executed**. What has been verified is that the configuration is internally consistent and that the application runs against SQLite with Neo4j absent.

## 26. CI/CD

`.github/workflows/ci.yml` defines two jobs, triggered on pushes to `main` and on all pull requests.

**Backend job** (`ubuntu-latest`, Python 3.12):

1. Installs `requirements-dev.txt`.
2. Installs frontend dependencies (needed by the browser journeys).
3. Prepares the browser stack best-effort — runs migrations and seeding against a temporary SQLite database, starts uvicorn, and starts geckodriver **only if** `firefox` and `geckodriver` are both present, otherwise logs that browser journeys will skip.
4. Starts the Vite dev server and waits for the services to answer.
5. Runs `ruff check .`.
6. Runs `python -m pytest`.

CI sets `DATABASE_URL` to a temporary SQLite path, a non-production `JWT_SECRET`, and `NEO4J_URI` to an unreachable port, so the suite deliberately exercises the graceful-degradation paths.

**Frontend job** (`ubuntu-latest`, Node 22): `npm ci` → `npm run lint` → `npm run build`.

**Not present:** deployment, image publishing, container image builds, secrets management, staging/production environments, and branch protection. CI is a quality gate only — there is no continuous deployment.

---

## 27. Project Structure

```
edugraph/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, lifespan, error handlers, /health
│   │   ├── config.py          Settings + JWT secret validation
│   │   ├── database.py        Engine, session, Base
│   │   ├── dependencies.py    get_current_user, require_role
│   │   ├── core/              security, exceptions, logging, rate_limit
│   │   ├── api/               router.py + 16 route modules
│   │   ├── schemas/           Pydantic contracts
│   │   ├── models/            26 SQLAlchemy models
│   │   ├── services/          Business logic
│   │   ├── algorithms/        7 pure scoring modules
│   │   ├── ai/                embeddings, llm, skill_extraction
│   │   ├── graph/             Neo4j client, builder, queries, algorithms
│   │   └── utils/             file_parser, text_cleaner, validators, helpers
│   ├── alembic/               Migrations (0001 initial, 0002 roles/classrooms)
│   ├── scripts/               Idempotent seeds + export_catalogue
│   ├── tests/                 unit, integration, contract, browser
│   ├── Dockerfile  requirements.txt  requirements-dev.txt  ruff.toml
├── frontend/
│   ├── src/                   App, components, contexts, hooks, services, styles
│   ├── eslint.config.js  vite.config.js  package.json  Dockerfile
├── neo4j/                     schema.cypher, constraints, indexes, queries/
├── data/
│   ├── processed/             Exported catalogue snapshots
│   └── synthetic/             Synthetic datasets
├── ml/
│   ├── evaluation/            Metric implementations
│   ├── notebooks/             3 analysis notebooks
│   └── models/                Empty (.gitkeep) — no trained models
├── docs/
│   ├── SRS.md  api/  architecture/  reports/  research/
│   └── EDUGRAPH_COMPLETE_DOCUMENTATION.md   ← this document
├── scripts/                   setup.sh, start-dev.sh
├── docker-compose.yml         backend + frontend (Neon PostgreSQL)
├── docker-compose.neo4j.yml   Optional Neo4j overlay
├── .github/workflows/ci.yml   GitHub Actions
├── DECISIONS.md               Dated architectural decision log
├── README.md
└── .env.example
```

## 28. Domain Model

Only entities that exist in the repository are listed.

| Entity | Table | Meaning |
|---|---|---|
| **User** | `users` | An authenticated account. Carries `role` ∈ {student, teacher, placement_admin}. |
| **StudentProfile** | `student_profiles` | Student-specific record: university, degree, graduation year, target career, classroom. 1:1 with User. |
| **Classroom** | `classrooms` | A teaching group with an assigned teacher (`teacher_user_id`). |
| **TeacherNote** | `teacher_notes` | A teacher's observation about a student, optionally about a specific skill. |
| **AuditLog** | `audit_logs` | Action/entity audit records. |
| **Skill** | `skills` | Canonical catalogue skill, with category and aliases. |
| **CareerRole** | `career_roles` | A career in the catalogue. |
| **CareerSkill** | `career_skills` | Career ↔ skill with `importance` and `target_proficiency`. |
| **SkillPrerequisite** | `skill_prerequisites` | Skill → prerequisite skill with `weight`. |
| **LearningResource** | `learning_resources` | A course/article/video the student can work through. |
| **ResourceSkill** | `resource_skills` | Resource ↔ skill link. |
| **Course** / **CourseSkill** | `courses`, `course_skills` | Formal course catalogue and its skills. |
| **CurriculumSubject** / **CurriculumSkill** | `curriculum_subjects`, `curriculum_skills` | University curriculum subjects and the skills they cover. |
| **StudentSkill** | `student_skills` | Per-student skill state: proficiency, confidence, freshness, status. |
| **SkillEvidence** | `skill_evidence` | Evidence backing a skill, pointing at its source table and row. |
| **LearningProgress** | `learning_progress` | A student's status on a learning resource. |
| **Education** / **AcademicRecord** | `education`, `academic_records` | Education history and per-subject records. |
| **Internship**, **Project**, **Certification** | same names | Experience and credential evidence. |
| **Document** / **DocumentProcessingJob** | `documents`, `document_processing_jobs` | Uploaded files and their extraction jobs. |
| **Recommendation** | `recommendations` | Stored recommendation payloads (schema present). |

**Not present in the data model:** departments, attendance, grades/marks, assignments, and timetables. Enrolment is implicit via `student_profiles.classroom_id` rather than a join table. No UI or API exposes these because they do not exist.

---

## 29. Business Logic

1. **Identity is derived, never supplied.** Student-facing endpoints resolve the profile from the authenticated `user_id`. Client-supplied student ids are accepted only where ownership is verified server-side.
2. **The role comes from the database.** `require_role` compares against `users.role`, never the JWT claim, so a forged token cannot escalate.
3. **Extraction never writes without approval.** `/api/skills/extract` returns candidates; only `/api/skills/commit` persists, and only what the student submits.
4. **Proficiency is evidence-weighted, not self-reported by default.** Source weights in `algorithms/proficiency.py` rank internships (60) and certifications (50) above courses (40) and projects (35), with résumé documents lowest (15) because a claim needs corroboration.
5. **Confidence rewards independent corroboration, not repetition.** `algorithms/confidence.py` scores by the *number of distinct* supporting source types (1 → 35, 2 → 65, 3 → 85, 4 → 95), so four claims from one table score lower than two claims from different tables.
6. **Evidence decays.** `algorithms/freshness.py` applies exponential decay with a 365-day half-life; no timestamp means freshness 1.0.
7. **Gap bucketing is ratio-based.** A skill is judged against the career's `target_proficiency`, not an absolute bar.
8. **Priority is always `deficit × importance`.** The same formula orders gaps, learning-path steps, and recommendation relevance.
9. **Readiness is weighted coverage, not a percentage of skills.** Weight-zero requirements are excluded from the denominator; partial proficiency earns proportional credit.
10. **Ranking is deterministic.** Every sort has an explicit tie-break, so identical inputs always produce identical ordering.
11. **Prerequisites order learning, and cycles never break the request.** The topological sort emits the highest-priority remaining skill when a cycle is detected.
12. **What-if is strictly hypothetical.** Validated against the career's requirements, clamped to [0, 1], never persisted, and scored with the same production functions.
13. **Progress is tracked state, not a scoring input.** Completing a resource does not automatically raise proficiency.
14. **The graph database is optional.** All analysis works from PostgreSQL alone; Neo4j failures degrade to empty payloads, never to errors.
15. **Admin scope is aggregate by design.** Placement admins never receive individual student records.
16. **Seeding is idempotent.** Re-running any seed script produces no duplicates — enforced by a dedicated test.

---

## 30. Current Capabilities

### ✅ Implemented and verified in the repository

- JWT authentication with bcrypt hashing, 60-minute expiry, inactive-account rejection
- Three-role RBAC enforced server-side against the persisted role; role-scoped frontend navigation
- IDOR protection by identity derivation and ownership checks, with `403`/`404` on violation
- Login rate limiting with `429` + `Retry-After`; expired-token rejection with `401`
- JWT secret validation that refuses to boot in production on a placeholder secret
- Résumé upload (PDF, DOCX), text extraction, and a review-before-commit skill pipeline
- Deterministic skill extraction with alias normalisation and an optional embedding fallback
- 56-skill catalogue across 8 categories; 18-career catalogue with weighted requirements
- Weighted skill-gap analysis with missing/weak/moderate/strong bucketing
- Evidence-weighted readiness score with four status levels
- Deterministic resource recommendation ranking
- Prerequisite-aware, cycle-safe learning-path ordering
- Non-persistent what-if readiness simulation
- Curriculum-gap analysis by university-matched subjects; learning-progress tracking
- Teacher dashboard: assigned classrooms, roster, scoped student detail, notes
- Admin dashboard: organisational aggregates and analytics
- Optional Neo4j projection with graceful degradation at read, sync, and startup
- 70 automated tests; ESLint and Ruff clean; production build clean; GitHub Actions CI
- Idempotent seeds covering users, classrooms, enrolment, catalogue, and courses
- Docker Compose for backend + frontend connected to Neon PostgreSQL, plus an optional Neo4j overlay

### ⚠️ Partially implemented

- **AI/LLM** — a complete LLM client, parser, and prompt set exist but are not wired into any runtime path; the active extraction path is deterministic.
- **Embeddings** — implemented and functional, but optional, lazily downloaded, and never required.
- **Learning resources** — the schema and ranking are general, but the seeded catalogue is small (3 resources), limiting recommendation variety.
- **Curriculum analysis** — matches subjects by university only; no grade or semester modelling.
- **Graph exploration** — Cypher is written and wired, but unexecuted (no Docker available), so only the degraded path is proven.
- **Frontend testing** — browser journeys exist in-repo, but there is no frontend unit-test framework.

### 🔮 Planned / Future

Drawn from explicit markers in the repository (SRS scope statements, `neo4j/schema.cypher` post-MVP labels, source comments) — **not** invented here:

- `Job` and `Industry` graph nodes, both labelled *post-MVP* in `neo4j/schema.cypher`
- Optional LLM-assisted skill extraction (client/parser/prompts already written)
- Richer learning-resource catalogue; CI/CD deployment (currently quality-gate only)

### ❌ Not implemented

- Departments, attendance, grades/marks, assignments, timetables (no models, APIs, or UI)
- Admin UI or API for provisioning users, roles, or classrooms
- URL routing, deep linking, and 404 handling (section state instead)
- Refresh tokens and server-side token revocation
- HTTP-only cookie session and CSRF protection; security response headers
- Continuous deployment / infrastructure as code
- Trained ML models (explicitly — see [§14](#14-machine-learning))

---

## 31. Known Limitations

1. **Docker, PostgreSQL, and Neo4j are unverified at runtime.** No container daemon was available in the development environment; Compose has never been booted. Configuration was reviewed statically only.
2. **No URL router.** Sections are React state, so there are no shareable URLs and no 404 page.
3. **In-memory rate limiting.** Per-process only; a multi-worker deployment would need Redis or equivalent.
4. **Tokens in `localStorage`** — convenient and CSRF-free, but exposed to XSS.
5. **No refresh or revocation.** A token is valid for its full 60 minutes.
6. **No CORS configuration.** Safe for the shipped same-origin topology; undefined for a split-origin deployment.
7. **No frontend unit tests or code-coverage measurement.**
8. **Small seeded learning-resource catalogue** (3 resources), which limits recommendation diversity.
9. **`data/processed/careers.json` is stale** — it holds 5 careers while the seed defines 18. Regenerate with `python -m scripts.export_catalogue`.
10. **`academic_records.json` in `data/synthetic/` is empty** (`[]`).
11. **Empty placeholder artefacts** — the four `docs/architecture/*.png` files, `docs/research/literature-review.md`, `docs/research/references.md`, both `docs/reports/*-template.md` files, and `LICENSE` are all 1 byte or empty.
12. **N+1 query in the teacher roster** — `teacher_service.list_students()` computes readiness and gap analysis per student in a loop. Harmless at demo scale; batch it before real classroom sizes.
13. **`audit_logs` write coverage was not confirmed** during this documentation pass.
14. **`recommendations` table** exists in the schema, but recommendations are computed on demand; persistent storage was not confirmed.
15. **A stray `venv/` directory at the repository root** (outside `edugraph/`) holds an unrelated Python virtual environment.
16. **The working tree is uncommitted** relative to HEAD `29f226e`, so test counts in older documentation may lag.

## 32. Production Readiness

### Ready today

- **Development** — fully working. Verified: 70 tests passing, ESLint and Ruff clean, production build clean, browser journeys passing against a live stack, and a fresh database migrating and seeding correctly.
- **Demo / academic evaluation** — suitable. Three seeded roles (student, teacher, placement admin) demonstrate the full workflow, and every number shown is derived from real data with visible loading, empty, and error states.

### Not yet proven

- **Staging / production.** The blocking items are deployment-level rather than code-level:
  1. Compose, PostgreSQL, and the Neo4j overlay have **never been executed** — run them on a Docker-capable host.
  2. `JWT_SECRET` must be set to a strong random value, with `APP_ENV=production` for the startup guard to engage.
  3. HTTPS termination, a reverse proxy, and security headers must be added.
  4. The single-process rate limiter must be replaced with shared storage if scaled horizontally.
  5. Logging is application-level only — no metrics, tracing, alerting, or monitoring.
  6. There is no backup or restore procedure for PostgreSQL.
  7. Loading capacity has not been tested.
  8. No account-recovery flow (password reset, email verification) exists.

---

## 33. Future Roadmap

Derived **only** from explicit markers in the repository — the SRS scope section, `neo4j/schema.cypher` post-MVP labels, and source-code comments. No items have been invented.

1. **Wire the LLM-assisted extraction path.** `LLMClient`, `parse_skill_candidates`, and the extraction prompts are complete and unreferenced; connecting them is the highest-value small change, with the deterministic path retained as fallback.
2. **Add the `Job` and `Industry` graph nodes**, both already named in `neo4j/schema.cypher` as post-MVP.
3. **Expand the learning-resource catalogue**, which currently holds only 3 seeded resources and thins out recommendations.
4. **Introduce URL routing** for deep linking and a 404 view.
5. **Add frontend unit tests and coverage measurement** (`pytest-cov`, plus a JS test runner).
6. **Verify and harden the container stack**, then move from in-memory to shared-store rate limiting.
7. **Fill the placeholder documentation artefacts** — the four empty architecture diagrams, the empty research/report templates, and the empty `LICENSE`.

---

## 34. Glossary

| Term | Meaning in EduGraph |
|---|---|
| **Skill** | A canonical, named capability in the catalogue (e.g. Python), with a category and aliases. |
| **Career** | A catalogue role (e.g. Data Analyst) defined by a weighted set of required skills. |
| **Importance** | How much a skill matters to a career; the weight in every priority calculation. |
| **Target proficiency** | The proficiency a career expects for a skill, on a 0–1 scale. |
| **Evidence** | A recorded source backing a skill — course, project, certification, internship, or résumé document — stored in `skill_evidence` with a strength value. |
| **Proficiency** | How well the student has a skill, 0–100. Derived from evidence weights, or self-declared. |
| **Confidence** | 0–100, based on how many *distinct* evidence types support the skill. |
| **Freshness** | 0–1, decaying exponentially with a 365-day half-life since the evidence was recorded. |
| **Skill gap** | The difference between a student's proficiency on a required skill and that career's target. |
| **Bucket** | Gap classification: `missing`, `weak`, `moderate`, or `strong`. |
| **Readiness** | Weighted percentage of a career's requirements met, 0–100, with a status band. |
| **Learning path** | A prerequisite-ordered sequence of the skills a student still needs, each with a priority. |
| **Prerequisite** | A skill that must be learned before another; modelled as a directed edge between skills. |
| **Recommendation** | A learning resource ranked by how much of the student's weighted unmet demand it covers. |
| **What-if** | A non-persistent simulation of the readiness score under hypothetical skill levels. |
| **RBAC** | Role-Based Access Control — access granted according to the user's stored role. |
| **IDOR** | Insecure Direct Object Reference — changing an id in a request to expose another user's data. EduGraph prevents these by deriving identity from the token and checking ownership. |
| **Embedding** | A numeric vector representing text meaning, so similar phrases can be compared. Used here only as a fallback when exact skill matching fails. |
| **Semantic matching** | Matching text to a skill by meaning rather than exact wording, via embeddings. |
| **Derived projection** | A database (Neo4j) holding no authoritative state, rebuildable from the primary database (PostgreSQL). |
| **JWT** | A signed token the client stores and sends with each request to prove identity. |
| **Graceful degradation** | Continuing to serve correct results when an optional dependency — Neo4j or an embedding model — is unavailable. |

## 35. Executive Summary

EduGraph is a student skill-intelligence platform that answers one question better than a self-rating questionnaire does: *given what I have actually done, how far am I from this career, and what should I learn next?*

A student uploads a résumé. The system extracts its text, identifies which skills are mentioned using canonical names and aliases, normalises them to a catalogue of 56 skills, and — critically — **shows the student what it found before writing anything**. The student approves. Each approved skill is then scored from evidence rather than assertion: an internship counts more than a course, a certification more than a project, and a résumé mention least of all, because a claim needs corroboration. Confidence reflects how many *independent* kinds of evidence exist, and freshness decays over time.

From those skills the system derives everything else. Career requirements carry both an importance weight and a target proficiency, so the gap between the two is classified as missing, weak, moderate, or strong. Those gaps determine a weighted readiness score — a partial bar, not a percentage of skills ticked. The same `deficit × importance` formula then orders both a prerequisite-aware learning path and the learning resources that best close those gaps. A what-if simulator answers "what if I learned Power BI?" by re-running the identical scoring functions over a copy of the data, so the answer is exactly what the student would really achieve.

The engineering emphasis is on **defensible correctness rather than black-box prediction**. Every score is reproducible arithmetic whose constants live in documented, unit-tested source files; every sort has an explicit tie-break; and the evaluation report states plainly that its scores are regression checks rather than research results. This is a deliberate trade: a reviewer can open any file in `app/algorithms/` and verify the maths by hand.

Equally deliberate is the security posture. Identity is always derived from the verified token rather than a request parameter, and authorization is re-checked on every request against the role stored in the database — so a tampered token claiming administrator rights still fails. Teachers see only the classrooms assigned to them; placement administrators see only aggregates, never an individual student; and cross-role access returns 403 while cross-classroom access returns 404, so the API does not even confirm that another student exists. Login is throttled, expired tokens are rejected and signed out cleanly, and the application refuses to start in production with a placeholder JWT secret.

Three roles share one coherent application. Students explore their own evidence, gaps, paths, and simulations. Teachers see the classes they are assigned and nothing else. Placement administrators get an organisational view — cohort totals, classroom sizes, career demand — without access to personal records. The same backend serves all three, and the same tests prove the boundaries between them.

The architecture is a conventional, well-layered Python/FastAPI service over PostgreSQL, with a React single-page frontend and an optional Neo4j projection for graph traversal. Neo4j is strictly derived — PostgreSQL remains authoritative, and every feature works without it. When the graph database is unavailable, the API degrades to empty payloads rather than failing, which is the pattern applied throughout: strong on degradation and on determinism, disciplined about not pretending to more than it does. The LLM client, its response parser, and its extraction prompts exist and are inspected by tests, but are deliberately **not** wired into the request path, and there are **no trained models** anywhere in the system.

With 70 passing tests across unit, integration, contract, and browser layers; clean lint and builds; a GitHub Actions pipeline gating every change; and idempotent seeding that makes a fresh database demo-ready in one command, the project is complete and demonstrable for development and evaluation. The remaining work is deployment-level rather than functional: verifying the Docker stack on a host that can run it, terminating HTTPS, and replacing the single-process rate limiter with shared storage before serving real users at scale.

---

*End of document.*
