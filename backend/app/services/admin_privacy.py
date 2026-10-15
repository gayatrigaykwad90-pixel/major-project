"""Disclosure controls for student-derived placement-admin aggregates."""

MIN_ADMIN_COHORT_SIZE = 5


def is_reportable_cohort(size: int) -> bool:
    """Zero is not a student cohort; nonempty groups need at least five people."""
    return size == 0 or size >= MIN_ADMIN_COHORT_SIZE


def all_cohorts_reportable(sizes) -> bool:
    """Require complementary suppression across a complete group breakdown."""
    return all(is_reportable_cohort(int(size)) for size in sizes)


def has_reportable_students(size: int) -> bool:
    """Gate organization-level student-derived metrics on five participants."""
    return size >= MIN_ADMIN_COHORT_SIZE


def reportable_student_count(size: int) -> int | None:
    """Return a count only when it meets the existing cohort policy.

    An empty cohort is safe to report; nonempty cohorts require five people.
    """
    return size if is_reportable_cohort(size) else None
