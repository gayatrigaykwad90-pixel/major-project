# Software Requirements Specification

## Role-based access and privacy

EduGraph has three roles: `student`, `teacher`, and `placement_admin`. A role is
carried in the JWT and authorization is enforced server-side.

Teachers may access identifiable student data only for students assigned to a
classroom they teach. A classroom is owned by `classrooms.teacher_user_id`, and
each student profile may belong to one classroom through nullable
`student_profiles.classroom_id`.

Placement administrators have an intentionally different data boundary:
analytics endpoints return career-level aggregates only. They must not return,
select into a response, or otherwise expose student IDs, names, notes, or
individual skill rows. This is a query-level requirement, not a frontend rule.

## Data additions

| Table/change | Required fields | Purpose |
| --- | --- | --- |
| `classrooms` | `id`, `name`, `teacher_user_id → users.id` | Teacher-owned student cohort |
| `student_profiles` | nullable `classroom_id → classrooms.id` | Classroom membership |
| `teacher_notes` | `id`, `teacher_id → users.id`, `student_id → student_profiles.id`, nullable `skill_id → skills.id`, `note`, `created_at` | Teacher guidance history |

## Access rules

- A teacher query must constrain student data through the teacher's own classroom membership.
- A teacher cannot read or write notes for a student outside their classroom.
- Students continue to access only their own profile and evidence.
- Admin analytics must use aggregation by career field. No returned record may include a student identifier or other individual-level attribute.

## Completion criteria

- Teacher lists and detail views use server-enforced classroom scope.
- A teacher can create general or skill-specific guidance notes.
- Admin career analytics expose target-student counts, average readiness, and common missing skills by career field only.
