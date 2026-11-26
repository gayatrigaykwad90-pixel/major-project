import { useCallback, useEffect, useState } from "react";
import { json, request } from "../../services/api";

export default function EnrollmentPanel({ mode }) {
  const [rows, setRows] = useState([]), [loading, setLoading] = useState(true);
  const [error, setError] = useState(""), [notice, setNotice] = useState(""), [busy, setBusy] = useState(null);
  const student = mode === "student";
  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try { setRows(await request(student ? "/student/classrooms" : "/teacher/enrollment-requests")); }
    catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }, [student]);
  useEffect(() => { refresh(); }, [refresh]);
  async function act(row, approve) {
    setBusy(row.request_id); setError(""); setNotice("");
    try {
      if (student) await request(`/student/classrooms/${row.classroom_id}/enrollment-request`, json("POST", {}));
      else await request(`/teacher/enrollment-requests/${row.request_id}/respond`, json("POST", { approve }));
      setNotice(student ? "Enrollment request submitted. The classroom status is shown below." : `Request ${approve ? "approved" : "rejected"}.`);
      await refresh();
    } catch (e) { setError(e.message); }
    finally { setBusy(null); }
  }
  return <section className="panel" aria-labelledby="enrollment-title">
    <h2 id="enrollment-title">{student ? "Classroom catalog" : "Enrollment requests"}</h2>
    {notice && <p className="success-text" role="status">{notice}</p>}
    {error && <p className="error" role="alert">{error} <button className="secondary" onClick={refresh}>Retry</button></p>}
    {loading ? <p role="status">Loading…</p> : rows.length ? <div className="list">{rows.map(row => <article className="list-row" key={student ? row.classroom_id : row.request_id}>
      <div><b>{student ? row.name : row.student_name}</b><small>{student ? `Teacher: ${row.teacher_name}` : `${row.classroom_name} · ${row.student_email}`}</small></div>
      <span className={`badge ${row.status === "approved" ? "tone-met" : row.status === "rejected" ? "tone-critical" : "tone-medium"}`}>{row.status || "not requested"}</span>
      {student ? row.status == null && <button className="primary" disabled={busy === row.classroom_id} onClick={() => act(row, true)}>{busy === row.classroom_id ? "Sending…" : "Request enrollment"}</button>
        : row.status === "pending" && <><button className="primary" disabled={busy === row.request_id} onClick={() => act(row, true)}>Approve</button><button className="secondary" disabled={busy === row.request_id} onClick={() => act(row, false)}>Reject</button></>}
    </article>)}</div> : <p className="empty">{student ? "No classrooms are currently available." : "No pending enrollment requests."}</p>}
    {student && rows.length === 0 && <p className="muted">Set a career goal in your profile or check back when matching classrooms are available.</p>}
  </section>;
}
