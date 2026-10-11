import { request, json } from "./api";

/* Student exam flow — every call is scoped server-side to the signed-in
   student's own classroom and attempt; these wrappers add no trust. */
export const getAssessments = () => request("/assessments");
export const startAttempt = (assessmentId) =>
  request(`/assessments/${assessmentId}/attempts`, json("POST", {}));
export const getAttemptHistory = (assessmentId) => request(`/assessments/${assessmentId}/attempts`);
export const getAttempt = (attemptId) => request(`/assessments/attempts/${attemptId}`);
export const saveAnswers = (attemptId, answers) =>
  request(`/assessments/attempts/${attemptId}/answers`, json("PUT", { answers }));
export const submitAttempt = (attemptId, answers) =>
  request(`/assessments/attempts/${attemptId}/submit`, json("POST", { answers }));
export const recordExamEvent = (attemptId, eventType, detail) =>
  request(`/assessments/attempts/${attemptId}/events`, json("POST", { event_type: eventType, detail }));
export const getAttemptEvents = (attemptId) => request(`/assessments/attempts/${attemptId}/events`);

/* Teacher authoring + results — re-authorized against owned classrooms on
   every request; another teacher's ids resolve to 404. */
export const getTeacherAssessments = () => request("/teacher/assessments");
export const getTeacherAssessment = (assessmentId) => request(`/teacher/assessments/${assessmentId}`);
export const createAssessment = (payload) => request("/teacher/assessments", json("POST", payload));
export const updateAssessment = (assessmentId, payload) =>
  request(`/teacher/assessments/${assessmentId}`, json("PATCH", payload));
export const addQuestion = (assessmentId, payload) =>
  request(`/teacher/assessments/${assessmentId}/questions`, json("POST", payload));
export const deleteQuestion = (assessmentId, questionId) =>
  request(`/teacher/assessments/${assessmentId}/questions/${questionId}`, json("DELETE", {}));
export const publishAssessment = (assessmentId) =>
  request(`/teacher/assessments/${assessmentId}/publish`, json("POST", {}));
export const unpublishAssessment = (assessmentId) =>
  request(`/teacher/assessments/${assessmentId}/unpublish`, json("POST", {}));
export const getAssessmentResults = (assessmentId) => request(`/teacher/assessments/${assessmentId}/results`);
export const getTeacherAttemptEvents = (assessmentId, attemptId) =>
  request(`/teacher/assessments/${assessmentId}/attempts/${attemptId}/events`);
export const overrideAttempt = (assessmentId, attemptId, payload) =>
  request(`/teacher/assessments/${assessmentId}/attempts/${attemptId}/override`, json("POST", payload));