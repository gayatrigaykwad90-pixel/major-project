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

export default function AdminDashboard({ data, greeting }) {
  const d = data || {};
  const assessment = d.assessment_summary || {};
  const learning = d.learning_activity || {};

  const [section, setSection] = useState("overview");
  const [pendingTeachers, setPendingTeachers] = useState([]);
  const [approvedTeachers, setApprovedTeachers] = useState([]);
  const [teachersLoading, setTeachersLoading] = useState(false);
  const [teacherActionId, setTeacherActionId] = useState(null);
  const [teacherError, setTeacherError] = useState("");
  const [teacherNotice, setTeacherNotice] = useState("");

  const loadTeachers = useCallback(async () => {
    setTeachersLoading(true);
    setTeacherError("");
    try {
      const [pending, approved] = await Promise.all([getPendingTeachers(), getApprovedTeachers()]);
      setPendingTeachers(pending);
      setApprovedTeachers(approved);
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

  const stat = (label, value, hint) => (
    <article className="stat-card" key={label}>
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
      {hint && <p className="stat-hint">{hint}</p>}
    </article>
  );

  // Get responsive grid columns based on screen width
  const getGridColumns = () => {
    const width = typeof window !== 'undefined' ? window.innerWidth : 1366;
    if (width >= 1366) return '5';
    if (width >= 1024) return '4';
    if (width >= 768) return '3';
    if (width >= 375) return '2';
    return '1';
  };

  const sectionNav = (
    <nav className="section-nav" aria-label="Dashboard sections">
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
          className={`section-button ${section === item.id ? "is-active" : ""}`}
          onClick={() => setSection(item.id)}
          aria-pressed={section === item.id}
        >
          {item.label}
        </button>
      ))}
    </nav>
  );

  return (
    <>
      <div className="dashboard-greeting-header">
        <div className="greeting-text-wrap">
          <h1>{greeting}</h1>
          <p>Organization-level aggregates across the program.</p>
        </div>
      </div>

      {sectionNav}

      {section === "overview" && (
        <section className="panel overview-section">
          <h2>Organization Overview</h2>
          <p className="section-intro">Institution-wide headcounts and catalog totals.</p>
          <div className="stat-grid" style={{ gridTemplateColumns: getGridColumns() + "fr" }}>
            {stat("Total students", d.total_students == null ? "Suppressed for privacy" : d.total_students, "Registered student accounts; hidden when fewer than five.")}
            {stat("Total teachers", d.total_teachers ?? "—")}
            {stat("Total classrooms", d.total_classrooms ?? "—")}
            {stat("Career pathways", d.total_careers ?? "—", "Distinct career roles in the catalog.")}
            {stat("Total assessments", assessment.assessment_count ?? "—")}
            {stat("Published assessments", assessment.published_assessment_count ?? "—", "Assessments released to students.")}
            {stat("Available resources", d.total_resources ?? "—", "Learning resources in the catalog.")}
            {stat("Students with graded results", d.assessment_summary?.graded_student_count == null ? "Suppressed for privacy" : d.assessment_summary.graded_student_count, "Unique students with at least one graded attempt.")}
            {stat("Students with learning activity", learning.students_with_activity == null ? "Suppressed for privacy" : learning.students_with_activity, "Students with recorded learning-progress activity.")}
            {stat("Pending enrollment requests", d.pending_enrollment_requests ?? "—", "Requests awaiting a teacher decision.")}
          </div>
        </section>
      )}

      {section === "careers" && (
        <section className="panel careers-section">
          <h2>Career Readiness and Skill Gaps</h2>
          <p className="section-intro">Aggregate, career-level figures — never individual student records. Cohorts below five students are suppressed.</p>
          {d.career_readiness?.length ? (
            <div className="career-grid">
              {d.career_readiness.map((row) => (
                <article className="career-card" key={row.career_id}>
                  <h3>{row.career_name}</h3>
                  <p>{row.target_student_count} target students · {row.average_readiness}% average readiness</p>
                  {row.common_missing_skills?.length ? (
                    <>
                      <strong>Common gaps:</strong>{" "}
                      {row.common_missing_skills.slice(0, 5).map((skill) => `${skill.skill_name} (${skill.student_count})`).join(", ")}
                    </>
                  ) : (
                    <p className="muted">No reportable gap groups.</p>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <p className="muted">No career cohorts meet the minimum privacy threshold.</p>
          )}
        </section>
      )}

      {section === "assessments" && (
        <section className="panel assessments-section">
          <h2>Assessment Analytics</h2>
          <p className="section-intro">Aggregate assessment performance. Unique students are counted once regardless of attempt count; the eight-attempt limit per student per assessment is enforced by the backend.</p>
          <div className="stat-grid" style={{ gridTemplateColumns: getGridColumns() + "fr" }}>
            {stat("Total assessments", assessment.assessment_count ?? "—")}
            {stat("Published assessments", assessment.published_assessment_count ?? "—")}
            {stat("Students with graded results", d.assessment_summary?.graded_student_count == null ? "Suppressed for privacy" : d.assessment_summary.graded_student_count, "Unique students — multiple attempts do not inflate this count.")}
            {stat("Average assessment score", d.assessment_summary?.average_percentage == null ? "Suppressed for privacy" : `${d.assessment_summary.average_percentage}%`, "Average of per-student best scores.")}
          </div>
          {d.aggregate_skill_gaps?.length ? (
            <>
              <h3>Most commonly reported skill gaps</h3>
              <div className="list">
                {d.aggregate_skill_gaps.map((row) => (
                  <div className="list-row" key={row.skill_name}>
                    <b>{row.skill_name}</b>
                    <span>{row.student_count} students below target</span>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <p className="muted">No reportable skill-gap groups; small cohorts are suppressed.</p>
          )}
        </section>
      )}

      {section === "classrooms" && (
        <section className="panel classrooms-section">
          <h2>Classrooms and Learning Insights</h2>
          <p className="section-intro">Aggregate classroom and enrollment information. Student access to classroom resources requires an approved enrollment request.</p>
          <div className="stat-grid" style={{ gridTemplateColumns: getGridColumns() + "fr" }}>
            {stat("Total classrooms", d.total_classrooms ?? "—")}
            {stat("Pending enrollment requests", d.pending_enrollment_requests ?? "—")}
            {stat("Students with learning activity", learning.students_with_activity == null ? "Suppressed" : learning.students_with_activity)}
          </div>
          <p className="muted">Detailed classroom-by-classroom breakdowns are available through the Classrooms API when every cohort meets the five-student privacy threshold.</p>
        </section>
      )}

      {section === "administration" && (
        <section className="panel administration-section">
          <h2>Administration</h2>
          <p className="section-intro">Organization-wide catalog and account oversight.</p>
          <div className="stat-grid" style={{ gridTemplateColumns: getGridColumns() + "fr" }}>
            {stat("Total teachers", d.total_teachers ?? "—")}
            {stat("Career pathways", d.total_careers ?? "—")}
            {stat("Skills in catalog", d.total_skills ?? "—")}
            {stat("Learning resources", d.total_resources ?? "—")}
            {stat("Pending enrollment requests", d.pending_enrollment_requests ?? "—")}
          </div>
          <p className="muted">Account provisioning and classroom management are performed through the teacher and admin APIs. Student self-registration is enabled; teacher and administrator accounts are provisioned by an administrator.</p>
        </section>
      )}

      {section === "teachers" && (
        <section className="panel teacher-accounts-section">
          <h2>Teacher Account Management</h2>
          <p className="section-intro">Review teacher registrations. Approval and verification are both required before teacher features are available.</p>
          {teacherError && <p className="error" role="alert">{teacherError}</p>}
          {teacherNotice && <p className="success" role="status">{teacherNotice}</p>}
          {teachersLoading && <p role="status">Loading teacher accounts…</p>}
          {!teachersLoading && !teacherError && (
            <>
              <h3>Pending Teacher Registrations</h3>
              {pendingTeachers.length ? (
                <div className="list">
                  {pendingTeachers.map(teacher => (
                    <article className="list-row" key={teacher.id}>
                      <div><b>{teacher.full_name}</b><p>{teacher.email}</p><small>Registered {new Date(teacher.created_at).toLocaleString()}</small></div>
                      <div className="form-actions">
                        <button type="button" className="primary" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "approve")}>{teacherActionId === teacher.id ? "Updating…" : "Approve"}</button>
                        <button type="button" className="secondary" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "reject")}>Reject</button>
                      </div>
                    </article>
                  ))}
                </div>
              ) : <p className="muted">No pending teacher registrations.</p>}

              <h3>Approved Teachers</h3>
              {approvedTeachers.length ? (
                <div className="list">
                  {approvedTeachers.map(teacher => (
                    <article className="list-row" key={teacher.id}>
                      <div><b>{teacher.full_name}</b><p>{teacher.email}</p><small>{teacher.is_active ? "Active" : "Suspended"} · registered {new Date(teacher.created_at).toLocaleString()}</small></div>
                      {teacher.is_active && <button type="button" className="secondary" disabled={teacherActionId !== null} onClick={() => reviewTeacher(teacher.id, "suspend")}>{teacherActionId === teacher.id ? "Updating…" : "Suspend"}</button>}
                    </article>
                  ))}
                </div>
              ) : <p className="muted">No approved teachers.</p>}
            </>
          )}
          {!teachersLoading && <button type="button" className="secondary" onClick={loadTeachers}>Refresh teacher accounts</button>}
        </section>
      )}
    </>
  );
}
