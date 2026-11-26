# Role access boundary

```text
Student JWT  → own profile, evidence, recommendations
Teacher JWT  → classrooms owned by teacher → student detail + notes
Admin JWT    → aggregate analytics + classroom/eligible-teacher allocation data
```

Every authenticated account can read its own identity from `GET /auth/me`;
the `role` field comes from `users.role`, never from a client-supplied value.

Teacher self-registration uses a dedicated endpoint which assigns the
`teacher` role and `pending` approval state server-side. The persisted state
must be approved, active, and email-verified in both login and the shared
authenticated-user dependency before any teacher API can run. Approval and
suspension endpoints require the persisted `placement_admin` role. Public
student registration remains student-only; there is no public administrator
registration path.

Admin analytics deliberately do not branch into student-detail data. Their SQL
contract groups by career and returns only aggregate fields, such as student
count, average readiness, and common missing-skill counts. Separate classroom
allocation endpoints expose classroom IDs/names and eligible teacher IDs and
names so placement admins can reassign teachers; they return no student data.

Teacher detail is allowed only after a classroom ownership check:

```sql
... FROM student_profiles sp
JOIN classrooms c ON c.id = sp.classroom_id
WHERE sp.id = :student_id AND c.teacher_user_id = :current_user_id
```

Admin analytics queries must not include `student_id`, `users.full_name`, or
individual score/evidence columns in their select list or response model.

## Small-cohort suppression

Placement-admin student-derived aggregates use a minimum cohort size of five.
Groups of one through four are suppressed. For a partition such as career or
classroom, the complete breakdown is suppressed if any nonempty group is below
five, including unassigned students; this complementary suppression prevents
recovering a hidden group by subtracting visible groups from an organization
total. Skill-gap lists and skill-signal lists are suppressed as a whole when
any career/skill or skill cohort is below five. Metrics that describe overall
assessment or learning activity are reported only when at least five distinct
students contribute. Assessment
results are averaged per student, so retakes do not increase one student's
weight; individual attempt counts, learning-history record counts, and
status-level learning breakdowns are not returned.

The admin API has no cohort filters or cross-tab endpoints. This threshold is a
minimum-cell disclosure control, not a formal differential-privacy guarantee;
operators should still avoid combining released reports with outside
information to infer a person's data.
