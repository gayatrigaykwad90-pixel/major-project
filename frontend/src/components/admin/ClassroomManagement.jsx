import { useCallback, useEffect, useState } from "react";
import { request, json } from "../../services/api";

const ClassroomManagement = () => {
  const [classrooms, setClassrooms] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [assigningClassroomId, setAssigningClassroomId] = useState(null);
  const [error, setError] = useState("");
  const [assignError, setAssignError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [classroomsRes, teachersRes] = await Promise.all([
        request("/admin/analytics/classrooms-with-careers"),
        request("/admin/analytics/available-teachers"),
      ]);
      setClassrooms(classroomsRes.classrooms || []);
      setTeachers(Array.isArray(teachersRes) ? teachersRes : []);
    } catch (err) {
      setError(err.message || "Could not load classroom and teacher data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAssignTeacher = async (classroomId, teacherId) => {
    setAssigningClassroomId(classroomId);
    setAssignError("");
    setSuccessMessage("");
    try {
      await request(
        `/admin/analytics/classrooms/${classroomId}/assign-teacher/${teacherId}`,
        json("POST", {}),
      );
      setSuccessMessage("Teacher assignment updated.");
      await loadData();
    } catch (err) {
      setAssignError(err.message || "Failed to assign teacher");
    } finally {
      setAssigningClassroomId(null);
    }
  };

  if (loading) return <p role="status">Loading classroom and teacher data…</p>;

  return (
    <section className="panel" aria-labelledby="classroom-management-title">
      <div className="admin-section-heading">
        <h2 id="classroom-management-title">Classroom & Teacher Allocation</h2>
        <button type="button" className="secondary" onClick={() => void loadData()} disabled={loading}>
          Refresh
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {assignError && <p className="error" role="alert">{assignError}</p>}
      {successMessage && <p className="success-text" role="status">{successMessage}</p>}
      {classrooms.length === 0 ? (
        <p className="empty">No classrooms found.</p>
      ) : (
        <div className="list">
          {classrooms.map((cls) => (
            <article className="list-row" key={cls.classroom_id}>
              <div>
                <b>{cls.classroom_name}</b>
                <small>Career role: {cls.career_role || "Not assigned"}</small>
              </div>
              <span>{cls.teacher_name || "No teacher assigned"}</span>
              <label>
                <span className="sr-only">Assign teacher for {cls.classroom_name}</span>
                <select
                  className="select-input"
                  value={cls.teacher_id || ""}
                  disabled={assigningClassroomId === cls.classroom_id || teachers.length === 0}
                  onChange={(event) => {
                    if (event.target.value) {
                      void handleAssignTeacher(cls.classroom_id, Number(event.target.value));
                    }
                  }}
                >
                  <option value="">Select teacher</option>
                  {teachers.map((teacher) => (
                    <option key={teacher.id} value={teacher.id}>
                      {teacher.full_name} ({teacher.email})
                    </option>
                  ))}
                </select>
              </label>
            </article>
          ))}
        </div>
      )}
      {teachers.length === 0 && (
        <p className="muted">No eligible teachers are currently available.</p>
      )}
    </section>
  );
};
export default ClassroomManagement;
