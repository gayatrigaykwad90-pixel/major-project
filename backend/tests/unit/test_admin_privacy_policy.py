from app.services.admin_privacy import (
    MIN_ADMIN_COHORT_SIZE,
    all_cohorts_reportable,
    has_reportable_students,
    is_reportable_cohort,
    reportable_student_count,
)


def test_admin_cohort_threshold_is_five() -> None:
    assert MIN_ADMIN_COHORT_SIZE == 5
    assert is_reportable_cohort(0)
    assert not is_reportable_cohort(1)
    assert not is_reportable_cohort(4)
    assert is_reportable_cohort(5)
    assert is_reportable_cohort(6)


def test_complete_breakdown_suppression_prevents_subtraction() -> None:
    assert all_cohorts_reportable([5, 8, 12])
    assert not all_cohorts_reportable([5, 3, 12])
    assert not all_cohorts_reportable([5, 0, 4])


def test_overall_student_metrics_require_five_contributors() -> None:
    assert not has_reportable_students(0)
    assert not has_reportable_students(4)
    assert has_reportable_students(5)


def test_student_headcount_suppression_boundaries() -> None:
    assert reportable_student_count(0) == 0
    assert reportable_student_count(1) is None
    assert reportable_student_count(4) is None
    assert reportable_student_count(5) == 5
    assert reportable_student_count(12) == 12
