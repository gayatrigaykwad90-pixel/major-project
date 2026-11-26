/*
 * EduGraph Admin Dashboard — organization-wide aggregates only.
 *
 * Every figure comes from the backend /api/admin/analytics/dashboard endpoint.
 * No individual student records are ever rendered here. Small cohorts are
 * suppressed by the API (minimum cohort size 5) and the frontend treats
 * suppressed values as "unavailable", never as zero.
 */
import { useCallback, useEffect, useState } from "react";
import {
  approveTeacher,
  getApprovedTeachers,
  getPendingTeachers,
  rejectTeacher,
  suspendTeacher,
} from "../../services/teacherAdminApi";
import "./AdminDashboard.css";
import ClassroomManagement from "../admin/ClassroomManagement";

export default function AdminDashboard({ data, greeting, apiState = "online" }) {
  const d = data || {};
  const assessment = d.assessment_summary || {};
  const learning = d.learning_activity || {};
  const [section, setSection] = useState("overview");
  const [pendingTeachers, setPendingTeachers] = useState([]);
  const [approvedTeachers, setApprovedTeachers] = useState([]);
  const [teachersLoading, setTeachersLoading] = useState(false);
  const [teachersLoaded, setTeachersLoaded] = useState(false);
  const [teacherActionId, setTeacherActionId] = useState(null);
  const [teacherError, setTeacherError] = useState("");
  const [teacherNotice, setTeacherNotice] = useState("");
  const [teacherFilter, setTeacherFilter] = useState("all");

  const isLoading = data == null && apiState !== "offline";
  const isUnavailable = data == null && apiState === "offline";
  const unavailableValue = isLoading ? "Loading…" : isUnavailable ? "Unavailable" : "—";
  const dashboardValue = (value) => data == null ? unavailableValue : value ?? "—";
  const privacyValue = (value) => data == null
    ? unavailableValue
    : value == null ? "Not enough data yet" : value;
  const emptyStateText = (message) => isLoading
    ? "Loading institutional data…"
    : isUnavailable
      ? "Institutional data is unavailable. Use the Refresh action above to try again."
      : message;

  const loadTeachers = useCallback(async () => {
    setTeachersLoading(true);
    setTeacherError("");
    try {
      const [pending, approved] = await Promise.all([getPendingTeachers(), getApprovedTeachers()]);
      setPendingTeachers(pending);
      setApprovedTeachers(approved);
      setTeachersLoaded(true);
    } catch (error) {
      setTeacherError(error.message || "Could not load teacher accounts.");
    } finally {
      setTeachersLoading(false);
    }
  }, []);

  useEffect(() => {
    if (section === "teachers") loadTeachers();
  }, [section, loadTeachers]);

  async function reviewTeacher(id, action) {
    setTeacherActionId(id);
    setTeacherError("");
    setTeacherNotice("");
    try {
      if (action === "approve") await approveTeacher(id);
      else if (action === "reject") await rejectTeacher(id);
      else await suspendTeacher(id);
      setTeacherNotice(action === "approve" ? "Teacher approved." : action === "reject" ? "Teacher registration rejected." : "Teacher account suspended.");
      await loadTeachers();
    } catch (error) {
      setTeacherError(error.message || "Could not update the teacher account.");
    } finally {
      setTeacherActionId(null);
    }
  }

  const stat = (label, value, hint) => {
    const isMessage = typeof value === "string" && value.length > 12;
    return (
      <article className="stat-card admin-stat-card" key={label}>
        <span className="stat-label">{label}</span>
        <strong className={isMessage ? "stat-value is-message" : "stat-value"}>{value}</strong>
        {hint && <p className="stat-hint">{hint}</p>}
      </article>
    );
  };

  const sectionNav = (
    <nav className="admin-section-nav" aria-label="Dashboard sections">
      {[
        { id: "overview", label: "Organization Overview" },
        { id: "careers", label: "Career Readiness" },
        { id: "assessments", label: "Assessment Analytics" },
        { id: "classrooms", label: "Classrooms & Enrollment" },
        { id: "teachers", label: "Teacher Accounts" },
        { id: "administration", label: "Administration" },
      ].map((item) => (
        <button
          key={item.id}
          type="button"
          className={`admin-section-button ${section === item.id ? "is-active" : ""}`}
          onClick={() => setSection(item.id)}
          aria-pressed={section === item.id}
        >
          {item.label}
        </button>
      ))}
    </nav>
  );

  return (
    <div className="admin-dashboard">
      {sectionNav}

      {section === "overview" && (
        <section className="admin-overview" aria-labelledby="admin-overview-title">
          <header className="admin-welcome">
            <p className="eyebrow">Institutional overview</p>
            <h2 id="admin-overview-title">{greeting || "Welcome back"}</h2>
            <p>Review organization-wide progress, data coverage, and follow-up areas.</p>
          </header>

          <section className="admin-pending panel" aria-labelledby="admin-pending-title">
            <div className="admin-section-heading">
              <div>
                <p className="eyebrow">Follow-up</p>
                <h3 id="admin-pending-title">Important pending actions</h3>
              </div>
            </div>
            <div className="admin-action-grid">
              <article className="admin-action-card">
                <span className="admin-action-label">Enrollment requests</span>
                <strong className="admin-action-value">{dashboardValue(d.pending_enrollment_requests)}</strong>
                <p>{data == null
                  ? isLoading ? "Loading enrollment status…" : "Enrollment status is unavailable."
                  : d.pending_enrollment_requests === 0
                    ? "No enrollment requests are awaiting a teacher decision."
                    : "Requests awaiting a teacher decision."}</p>
              </article>
              <article className="admin-action-card">
                <span className="admin-action-label">Teacher registrations</span>
                <p>Review registration requests and manage approved teacher accounts.</p>
                <button type="button" className="secondary" onClick={() => setSection("teachers")}>
                  Review teacher accounts
                </button>
              </article>
            </div>
          </section>

          <section className="admin-kpis" aria-labelledby="admin-kpi-title">
            <div className="admin-section-heading">
              <div>
                <p className="eyebrow">At a glance</p>
                <h3 id="admin-kpi-title">Institution snapshot</h3>
              </div>
              <p className="admin-privacy-note">Student figures are aggregate-only; cohorts under five are not displayed.</p>
            </div>
            <div className="stat-grid admin-stat-grid">
              {stat("Total students", privacyValue(d.total_students), "Registered student accounts.")}
              {stat("Total teachers", dashboardValue(d.total_teachers))}
              {stat("Total classrooms", dashboardValue(d.total_classrooms))}
              {stat("Career pathways", dashboardValue(d.total_careers), "Distinct career roles in the catalog.")}
              {stat("Total assessments", dashboardValue(assessment.assessment_count))}
              {stat("Published assessments", dashboardValue(assessment.published_assessment_count), "Released to students.")}
              {stat("Available resources", dashboardValue(d.total_resources), "Learning resources in the catalog.")}
              {stat(
                "Students with graded results",
                privacyValue(assessment.graded_student_count),
                assessment.graded_student_count === 0
                  ? "No graded activity recorded yet."
                  : "Unique students with a graded result.",
              )}
              {stat(
                "Students with learning activity",
                privacyValue(learning.students_with_activity),
                learning.students_with_activity === 0
                  ? "No learning activity recorded yet."
                  : "Students with recorded learning progress.",
              )}
              {stat("Pending enrollment requests", dashboardValue(d.pending_enrollment_requests), "Awaiting a teacher decision.")}
            </div>
          </section>

          <div className="admin-overview-insights">
            <section className="panel admin-insight-panel" aria-labelledby="admin-assessment-summary-title">
              <p className="eyebrow">Assessment summary</p>
              <h3 id="admin-assessment-summary-title">Assessment outcomes</h3>
              <div className="admin-summary-row">
                <span>Average score</span>
                <strong>{assessment.average_percentage == null
                  ? data == null ? unavailableValue : "Not enough data yet"
                  : `${assessment.average_percentage}%`}</strong>
              </div>
              <div className="admin-summary-row">
                <span>Students with graded results</span>
                <strong>{privacyValue(assessment.graded_student_count)}</strong>
              </div>
              <p className="admin-privacy-note">Scores are based on per-student results and shown only when the minimum cohort is met.</p>
            </section>
            <section className="panel admin-insight-panel" aria-labelledby="admin-learning-summary-title">
              <p className="eyebrow">Learning activity</p>
              <h3 id="admin-learning-summary-title">Learning engagement</h3>
              <div className="admin-summary-row">
                <span>Students with activity</span>
                <strong>{privacyValue(learning.students_with_activity)}</strong>
              </div>
              <p>{data == null
                ? isLoading ? "Loading learning activity…" : "Learning activity data is unavailable."
                : learning.students_with_activity === 0
                  ? "No learning activity recorded yet."
                  : learning.students_with_activity == null
                    ? "Not enough data yet to show this aggregate."
                    : "Students with recorded learning-progress activity."}</p>
              <p className="admin-privacy-note">Individual student activity is never shown in this dashboard.</p>
            </section>
          </div>
        </section>
      )}

      {section === "careers" && (
        <section className="panel admin-section-panel">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">Institutional outcomes</p>
              <h2>Career Readiness</h2>
            </div>
            <p className="admin-privacy-note">Career summaries are shown only for cohorts of at least five students.</p>
          </div>
          <p className="section-intro">Compare readiness across career pathways and see the most common aggregate skill gaps.</p>
          {d.career_readiness?.length ? (
            <div className="career-grid admin-career-grid">
              {d.career_readiness.map((row) => (
                <article className="career-card admin-career-card" key={row.career_id}>
                  <h3>{row.career_name}</h3>
                  <div className="admin-career-metrics">
                    <div>
                      <span>Target students</span>
                      <strong>{row.target_student_count}</strong>
                    </div>
                    <div>
                      <span>Average readiness</span>
                      <strong>{row.average_readiness}%</strong>
                    </div>
                  </div>
                  <div className="admin-skill-groups">
                    <h4>Common missing skills</h4>
                    {row.common_missing_skills?.length ? (
                      <ul className="admin-skill-list">
                        {row.common_missing_skills.slice(0, 5).map((skill) => (
                          <li key={skill.skill_name}>
                            <span>{skill.skill_name}</span>
                            <strong>{skill.student_count} students</strong>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="muted">Not enough data yet to show skill-gap groups.</p>
                    )}
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <p className="admin-empty-state" role={isLoading ? "status" : undefined}>
              {emptyStateText("Not enough data yet. Career summaries are shown only when the five-student privacy threshold is met.")}
            </p>
          )}
        </section>
      )}

      {section === "assessments" && (
        <section className="panel admin-section-panel">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">Performance</p>
              <h2>Assessment Analytics</h2>
            </div>
            <p className="admin-privacy-note">Student summaries are aggregate-only and honor the five-student privacy threshold.</p>
          </div>
          <p className="section-intro">Understand assessment availability and aggregate student outcomes.</p>
          <div className="stat-grid admin-stat-grid admin-assessment-grid">
            {stat("Total assessments", dashboardValue(assessment.assessment_count))}
            {stat("Published assessments", dashboardValue(assessment.published_assessment_count))}
            {stat(
              "Students with graded results",
              privacyValue(assessment.graded_student_count),
              "Unique students; multiple attempts do not inflate this count.",
            )}
            {stat(
              "Average assessment score",
              assessment.average_percentage == null
                ? data == null ? unavailableValue : "Not enough data yet"
                : `${assessment.average_percentage}%`,
              "Average of per-student results.",
            )}
          </div>
          <section className="admin-detail-panel" aria-labelledby="admin-skill-gaps-title">
            <div className="admin-section-heading">
              <div>
                <h3 id="admin-skill-gaps-title">Aggregate skill gaps</h3>
                <p className="muted">Most commonly reported gaps across reportable cohorts.</p>
              </div>
            </div>
            {d.aggregate_skill_gaps?.length ? (
              <div className="admin-gap-list">
                {d.aggregate_skill_gaps.map((row) => (
                  <div className="admin-gap-row" key={row.skill_name}>
                    <b>{row.skill_name}</b>
                    <span>{row.student_count} students below target</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="admin-empty-state" role={isLoading ? "status" : undefined}>
                {emptyStateText("Not enough data yet. Skill-gap groups are shown only when the privacy threshold is met.")}
              </p>
            )}
          </section>
        </section>
      )}

      {section === "classrooms" && (
        <section className="panel admin-section-panel">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">Enrollment</p>
              <h2>Classrooms & Enrollment</h2>
            </div>
            <p className="admin-privacy-note">Classroom details remain aggregate-only.</p>
          </div>
          <p className="section-intro">Review classroom coverage, enrollment demand, and learning participation.</p>
          <div className="stat-grid admin-stat-grid admin-classroom-grid">
            {stat("Total classrooms", dashboardValue(d.total_classrooms))}
            {stat("Pending enrollment requests", dashboardValue(d.pending_enrollment_requests), "Awaiting a teacher decision.")}
            {stat(
              "Students with learning activity",
              privacyValue(learning.students_with_activity),
              learning.students_with_activity === 0 ? "No activity recorded yet." : "Aggregate learning progress.",
            )}
          </div>
          <div className="admin-enrollment-note">
            <h3>{data == null ? "Enrollment status" : d.pending_enrollment_requests === 0 ? "Enrollment is up to date" : "Enrollment follow-up"}</h3>
            <p>{data == null
              ? isLoading
                ? "Loading enrollment status…"
                : "Enrollment information is unavailable. Use the Refresh action above to try again."
              : d.pending_enrollment_requests === 0
                ? "There are no requests waiting for a teacher decision."
                : "Pending requests are reviewed by teachers. Student access to classroom resources requires an approved enrollment."}</p>
          </div>
        </section>
      )}
      {section === "classrooms" && <ClassroomManagement />}

      {section === "administration" && (
        <section className="panel admin-section-panel">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">Catalog & oversight</p>
              <h2>Administration</h2>
            </div>
          </div>
          <p className="section-intro">Organization-wide catalog totals and account oversight.</p>
          <div className="stat-grid admin-stat-grid admin-administration-grid">
            {stat("Total teachers", dashboardValue(d.total_teachers))}
            {stat("Career pathways", dashboardValue(d.total_careers))}
            {stat("Skills in catalog", dashboardValue(d.total_skills))}
            {stat("Learning resources", dashboardValue(d.total_resources))}
            {stat("Pending enrollment requests", dashboardValue(d.pending_enrollment_requests))}
          </div>
          <div className="admin-enrollment-note">
            <h3>Teacher account oversight</h3>
            <p>Review teacher registrations and manage approved teacher accounts.</p>
            <button type="button" className="secondary" onClick={() => setSection("teachers")}>
              Open teacher accounts
            </button>
          </div>
        </section>
      )}

      {section === "teachers" && (
        <section className="panel admin-section-panel teacher-accounts-section">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">Account oversight</p>
              <h2>Teacher Accounts</h2>
            </div>
            <button type="button" className="secondary" onClick={loadTeachers} disabled={teachersLoading}>
              {teachersLoading ? "Updating…" : "Refresh teacher accounts"}
            </button>
          </div>
          <p className="section-intro">Review teacher registrations and manage approved accounts. Approval and verification are both required before teacher features are available.</p>
          <div className="admin-teacher-toolbar" role="group" aria-label="Filter teacher accounts">
            {["all", "pending", "approved"].map((value) => (
              <button
                key={value}
                type="button"
                className={teacherFilter === value ? "chip is-active" : "chip"}
                onClick={() => setTeacherFilter(value)}
                aria-pressed={teacherFilter === value}
              >
                {value.charAt(0).toUpperCase() + value.slice(1)}
              </button>
            ))}
          </div>
          {teacherError && <p className="error" role="alert">{teacherError}</p>}
          {teacherNotice && <p className="success" role="status">{teacherNotice}</p>}
          {teachersLoading && <p className="admin-empty-state" role="status">Loading teacher accounts…</p>}
          {!teachersLoading && !teacherError && teachersLoaded && (
            <>
              {teacherFilter !== "approved" && (
              <section className="admin-teacher-group" aria-labelledby="pending-teachers-title">
                <div className="admin-section-heading">
                  <h3 id="pending-teachers-title">Pending registrations</h3>
                  <span className="badge">{pendingTeachers.length}</span>
                </div>
                {pendingTeachers.length ? (
                  <div className="admin-teacher-list">
                    {pendingTeachers.map((teacher) => (
                      <article className="admin-teacher-row" key={teacher.id}>
                        <div className="admin-teacher-details">
                          <b>{teacher.full_name}</b>
                          <span>{teacher.email}</span>
                          <small>Registered {new Date(teacher.created_at).toLocaleString()}</small>
                        </div>
                        <div className="admin-teacher-actions">
                          <button type="button" className="primary" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "approve")}>
                            {teacherActionId === teacher.id ? "Updating…" : "Approve"}
                          </button>
                          <button type="button" className="secondary" title="Reject this teacher registration" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "reject")}>
                            Reject
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : <p className="admin-empty-state">No pending teacher registrations.</p>}
              </section>
              )}

              {teacherFilter !== "pending" && (
              <section className="admin-teacher-group" aria-labelledby="approved-teachers-title">
                <div className="admin-section-heading">
                  <h3 id="approved-teachers-title">Approved teachers</h3>
                  <span className="badge">{approvedTeachers.length}</span>
                </div>
                {approvedTeachers.length ? (
                  <div className="admin-teacher-list">
                    {approvedTeachers.map((teacher) => (
                      <article className="admin-teacher-row" key={teacher.id}>
                        <div className="admin-teacher-details">
                          <b>{teacher.full_name}</b>
                          <span>{teacher.email}</span>
                          <small>{teacher.is_active ? "Active" : "Suspended"} · registered {new Date(teacher.created_at).toLocaleString()}</small>
                        </div>
                        <div className="admin-teacher-actions">
                          <span className={`badge ${teacher.is_active ? "tone-good" : "tone-low"}`}>{teacher.is_active ? "Active" : "Suspended"}</span>
                          {teacher.is_active && (
                            <button type="button" className="secondary" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "suspend")}>
                              {teacherActionId === teacher.id ? "Updating…" : "Suspend"}
                            </button>
                          )}
                        </div>
                      </article>
                    ))}
                  </div>
                ) : <p className="admin-empty-state">No approved teachers.</p>}
              </section>
              )}
            </>
          )}
          {!teachersLoading && !teacherError && !teachersLoaded && (
            <p className="admin-empty-state" role="status">Teacher account data has not been loaded yet.</p>
          )}
        </section>
      )}
    </div>
  );
}
