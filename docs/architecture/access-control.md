# Role access boundary

```text
Student JWT  → own profile, evidence, recommendations
Teacher JWT  → classrooms owned by teacher → student detail + notes
Admin JWT    → GROUP BY career_id / classroom → aggregate analytics only
```

Every authenticated account can read its own identity from `GET /auth/me`;
the `role` field comes from `users.role`, never from a client-supplied value.

The admin path deliberately does not branch into student-detail data. Its SQL
contract groups by career and returns only aggregate fields, such as student
count, average readiness, and common missing-skill counts.

Teacher detail is allowed only after a classroom ownership check:

```sql
... FROM student_profiles sp
JOIN classrooms c ON c.id = sp.classroom_id
WHERE sp.id = :student_id AND c.teacher_user_id = :current_user_id
```

Admin queries must not include `student_id`, `users.full_name`, or individual
score/evidence columns in their select list or response model.
