"""Real-browser verification of Student/Teacher/Admin dashboards — 47 checks.

Ports the Firefox + geckodriver audit harness into pytest as three journey
tests: student (15 checks), teacher (17), admin (15). Student and teacher
journeys also open the assessments workspace (exam list / teacher manager).

Needs a live stack: geckodriver on :4444, the frontend dev server on :5173 and
the backend API on :8000 (proxied by vite as /api). When any part is missing
(e.g. plain unit-test runs or CI) the whole module skips with a clear reason.

Override via env: EDUGRAPH_WEBDRIVER_URL, EDUGRAPH_APP_URL, EDUGRAPH_API_URL,
EDUGRAPH_SHOTS_DIR (screenshots land there, default /tmp). Stdlib-only client —
geckodriver must be started separately (``geckodriver --port 4444``).
"""

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

DRIVER = os.environ.get("EDUGRAPH_WEBDRIVER_URL", "http://localhost:4444")
APP = os.environ.get("EDUGRAPH_APP_URL", "http://localhost:5173")
API = os.environ.get("EDUGRAPH_API_URL", "http://localhost:8000")
SHOTS_DIR = os.environ.get("EDUGRAPH_SHOTS_DIR", "/tmp")

ELEMENT_KEY = "element-6066-11e4-a52e-4f735466cecf"
DEMO_PASSWORD = "demo-password"


def probe(url):
    """Return None when the URL answers (any HTTP status), else a reason."""
    try:
        with urllib.request.urlopen(url, timeout=3):
            return None
    except urllib.error.HTTPError:
        return None
    except Exception as exc:
        return f"{url} unreachable ({type(exc).__name__}: {exc})"


def missing_stack():
    missing = []
    for label, url in (
        ("geckodriver", f"{DRIVER}/status"),
        ("frontend dev server", f"{APP}/"),
        ("backend API", f"{API}/health"),
    ):
        reason = probe(url)
        if reason:
            missing.append(f"{label} -> {reason}")
    return missing


def local_llm_key_configured():
    if os.environ.get("LLM_API_KEY", "").strip() or os.environ.get("OPENAI_API_KEY", "").strip():
        return True
    root_env = Path(__file__).resolve().parents[3] / ".env"
    if not root_env.is_file():
        return False
    for line in root_env.read_text().splitlines():
        key, separator, value = line.partition("=")
        if (
            separator
            and key.strip() in {"LLM_API_KEY", "OPENAI_API_KEY"}
            and value.strip().strip("\"'")
        ):
            return True
    return False


MISSING = missing_stack()
pytestmark = pytest.mark.skipif(
    bool(MISSING),
    reason=("live browser stack unavailable: " + "; ".join(MISSING)) if MISSING else "",
)


def wd(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        DRIVER + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read())["value"]


def start_session():
    value = wd(
        "POST",
        "/session",
        {
            "capabilities": {
                "alwaysMatch": {
                    "browserName": "firefox",
                    "moz:firefoxOptions": {
                        "args": ["-headless"],
                        "prefs": {"dom.webnotifications.enabled": False},
                    },
                }
            }
        },
    )
    sid = value["sessionId"]
    wd("POST", f"/session/{sid}/window/rect", {"x": 0, "y": 0, "width": 1440, "height": 1000})
    return sid


def js(sid, script, *args):
    return wd("POST", f"/session/{sid}/execute/sync", {"script": script, "args": list(args)})


def js_async(sid, script, *args):
    """Run an async script; the trailing WebDriver callback resolves the value."""
    return wd("POST", f"/session/{sid}/execute/async", {"script": script, "args": list(args)})


def wait_for(sid, script, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if js(sid, script):
                return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def find(sid, selector):
    return wd("POST", f"/session/{sid}/element", {"using": "css selector", "value": selector})[
        ELEMENT_KEY
    ]


def send_keys(sid, selector, text):
    element = find(sid, selector)
    wd("POST", f"/session/{sid}/element/{element}/value", {"text": text, "value": list(text)})


def click_button(sid, label):
    """Click the first <button> whose trimmed text matches label exactly."""
    return js(
        sid,
        "const label = arguments[0];"
        "const el = [...document.querySelectorAll('button')]"
        "  .find(b => b.textContent.trim() === label);"
        "if (!el) return false; el.click(); return true;",
        label,
    )


def sign_in(sid, email, password):
    wd("POST", f"/session/{sid}/url", {"url": APP})
    if not wait_for(sid, "return !!document.querySelector('.landing-header')"):
        return False
    if not click_button(sid, "Log in"):
        return False
    # The landing "Log in" CTA opens the role-selection step; pick the chip that
    # matches the demo account so the auth form opens pre-labelled with it.
    if not wait_for(
        sid,
        "return !!document.querySelector('input[type=email]')"
        " || !!document.querySelector('.role-option')",
    ):
        return False
    if not js(sid, "return !!document.querySelector('input[type=email]')"):
        role = {
            "rahul@example.com": "student",
            "teacher@example.com": "teacher",
            "admin@example.com": "admin",
        }.get(email)
        picked = role and js(
            sid,
            "const el = document.querySelector('.role-option[data-role=\"' + arguments[0] + '\"]');"
            "if (!el) return false; el.click(); return true;",
            role,
        )
        if not picked:
            return False
        if not wait_for(sid, "return !!document.querySelector('input[type=email]')"):
            return False
    send_keys(sid, "input[type=email]", email)
    send_keys(sid, "input[type=password]", password)
    click_button(sid, "Sign in")
    return wait_for(sid, "return !!document.querySelector('.topnav')")


def sign_out(sid):
    element = find(sid, ".topnav-user .icon-button")
    wd("POST", f"/session/{sid}/element/{element}/click", {})
    return wait_for(sid, "return !!document.querySelector('.landing-header')")


def nav_labels(sid):
    return js(
        sid,
        "return [...document.querySelectorAll('.topnav-links .topnav-link')]"
        ".map(b => b.textContent.trim());",
    )


def body_text(sid):
    return js(sid, "return document.body.innerText;")


def eyebrow(sid):
    return js(
        sid,
        "const el = document.querySelector('.page-head .eyebrow');return el ? el.textContent : '';",
    )


def shot(sid, name):
    """Best-effort screenshot; never fails the suite."""
    try:
        data = wd("GET", f"/session/{sid}/screenshot")
        os.makedirs(SHOTS_DIR, exist_ok=True)
        with open(os.path.join(SHOTS_DIR, f"edugraph_{name}.png"), "wb") as fh:
            fh.write(base64.b64decode(data))
    except Exception as exc:
        print(f"INFO  screenshot {name} skipped: {exc}")


def fetch_me_name(sid):
    """Call GET /api/auth/me from inside the page with the session token."""
    return js_async(
        sid,
        "const done = arguments[arguments.length - 1];"
        "fetch('/api/auth/me', {headers: {Authorization: 'Bearer ' + "
        "localStorage.getItem('edugraph.access_token')}})"
        "  .then(r => r.json()).then(m => done(m.full_name || null))"
        "  .catch(() => done(null));",
    )


def api_status(sid, path):
    """HTTP status of an API call made from the page with the session token."""
    return js_async(
        sid,
        "const done = arguments[arguments.length - 1];"
        "const path = arguments[0];"
        "fetch(path, {headers: {Authorization: 'Bearer ' + "
        "localStorage.getItem('edugraph.access_token')}})"
        "  .then(r => done(r.status)).catch(() => done(0));",
        path,
    )


def footer_skill_type(sid):
    return js(
        sid,
        "const el = [...document.querySelectorAll('.site-footer li')]"
        ".find(li => li.textContent.trim() === 'Skills');"
        "return el ? el.querySelector('button') ? 'button' "
        ": el.querySelector('span') ? 'static' : '?' : 'missing';",
    )


class CheckLog:
    """Collects named checks and reports them in a single assertion."""

    def __init__(self):
        self.results = []

    def check(self, name, condition, detail=""):
        ok = bool(condition)
        self.results.append((name, ok, str(detail)))
        print(
            ("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True
        )

    def assert_all(self):
        failed = [f"{name} [{detail}]" for name, ok, detail in self.results if not ok]
        passed = len(self.results) - len(failed)
        assert not failed, f"{passed}/{len(self.results)} checks passed; failed:\n  " + "\n  ".join(
            failed
        )


def check_refresh(log, sid, role):
    """Click the dashboard Refresh button and assert it settles cleanly (3 checks)."""
    button = find(sid, ".top-actions button.secondary")
    wd("POST", f"/session/{sid}/element/{button}/click", {})
    seen_busy = wait_for(
        sid,
        "const b = document.querySelector('.top-actions button.secondary');"
        "return !!b && b.textContent.trim() === 'Updating…';",
        timeout=5,
    )
    settled = wait_for(
        sid,
        "const b = document.querySelector('.top-actions button.secondary');"
        "return !!b && b.textContent.trim() === 'Refresh';",
    )
    pill = js(
        sid, "const p = document.querySelector('.status-pill'); return p ? p.textContent : '';"
    )
    errored = js(sid, "return !!document.querySelector('.error-banner');")
    log.check(f"{role}: Refresh returns to idle", settled)
    log.check(
        f"{role}: API status pill online after refresh",
        pill.strip() == "API connected",
        pill.strip(),
    )
    log.check(f"{role}: no error banner after refresh", not errored)
    print(f"INFO  {role}: busy state observed={seen_busy}")


def verify_student(log, sid):
    log.check("student: sign-in succeeds", sign_in(sid, "rahul@example.com", DEMO_PASSWORD))
    wait_for(
        sid,
        "return document.querySelector('.topnav-user-name')?.textContent.trim() === 'Rahul Sharma'",
        timeout=15,
    )
    name = js(sid, "return document.querySelector('.topnav-user-name').textContent.trim();")
    log.check("student: TopNav shows real name from /auth/me", name == "Rahul Sharma", name)
    me_name = fetch_me_name(sid)
    log.check(
        "student: in-page GET /auth/me returns the same name", me_name == name, f"me={me_name!r}"
    )
    nav = nav_labels(sid)
    log.check(
        "student: navigation is the student set",
        nav == [
            "Dashboard", "Skills", "Careers", "Skill gaps", "Learning path",
            "AI Coach", "Profile", "Classrooms", "Assessments",
        ],
        str(nav),
    )
    log.check("student: no staff nav items", "Students" not in nav and "Analytics" not in nav)
    eye = eyebrow(sid)
    log.check("student: eyebrow marks the student workspace", "Student workspace" in eye, eye)
    body = body_text(sid)
    log.check(
        "student: dashboard greeting renders", "Your dashboard uses your career target" in body
    )
    log.check("student: API status online", "API connected" in body)
    log.check(
        "student: dashboard shows backend skill data (Python from /api/skills)", "Python" in body
    )
    log.check(
        "student: no teacher/admin sections rendered",
        "Teacher dashboard" not in body
        and "Admin dashboard" not in body
        and "Teacher workspace" not in body
        and "Placement Admin workspace" not in body,
    )
    log.check(
        "student: footer Skills link is active (unchanged behavior)",
        footer_skill_type(sid) == "button",
        footer_skill_type(sid),
    )
    teacher_status = api_status(sid, "/api/teacher/classrooms")
    admin_status = api_status(sid, "/api/admin/analytics/overview")
    log.check("student: teacher endpoint blocked (403)", teacher_status == 403, str(teacher_status))
    log.check("student: admin endpoint blocked (403)", admin_status == 403, str(admin_status))
    shot(sid, "student_dashboard")
    log.check("student: opens Assessments section", click_button(sid, "Assessments"))
    log.check(
        "student: assessments section renders",
        wait_for(
            sid,
            "return document.body.innerText.includes('Assessments in your classroom')"
            " || document.body.innerText.includes('No assessments have been published')",
        ),
    )
    shot(sid, "student_assessments")


def verify_teacher(log, sid):
    log.check("teacher: sign-in succeeds", sign_in(sid, "teacher@example.com", DEMO_PASSWORD))
    wait_for(
        sid,
        "return document.querySelector('.topnav-user-name')?.textContent.trim() === 'Priya Menon'",
        timeout=15,
    )
    name = js(sid, "return document.querySelector('.topnav-user-name').textContent.trim();")
    log.check("teacher: TopNav shows real name from /auth/me", name == "Priya Menon", name)
    me_name = fetch_me_name(sid)
    log.check(
        "teacher: in-page GET /auth/me returns the same name", me_name == name, f"me={me_name!r}"
    )
    nav = nav_labels(sid)
    log.check(
        "teacher: navigation includes dashboard, students, and assessments",
        nav == ["Dashboard", "Students", "Enrollment requests", "Assessments"],
        str(nav),
    )
    eye = eyebrow(sid)
    log.check("teacher: eyebrow marks the teacher workspace", "Teacher workspace" in eye, eye)
    body = body_text(sid)
    log.check("teacher: greeting renders", "Classroom aggregates and learning signals" in body)
    log.check("teacher: sees assigned classroom from backend", "Demo Classroom" in body)
    log.check("teacher: classroom shows enrolled count", "1 student" in body)
    log.check(
        "teacher: out-of-role footer link is static text",
        footer_skill_type(sid) == "static",
        footer_skill_type(sid),
    )
    shot(sid, "teacher_dashboard")
    check_refresh(log, sid, "teacher")
    log.check("teacher: opens Students roster", click_button(sid, "Students"))
    wait_for(sid, "return document.body.innerText.includes('Rahul Sharma')", timeout=10)
    body = body_text(sid)
    log.check("teacher: roster lists enrolled Rahul Sharma", "Rahul Sharma" in body)
    log.check("teacher: roster heading present", "Students in your classrooms" in body)
    shot(sid, "teacher_students")
    log.check("teacher: opens Assessments workspace", click_button(sid, "Assessments"))
    log.check(
        "teacher: assessments workspace renders",
        wait_for(sid, "return document.body.innerText.includes('Manage assessments')"),
    )
    shot(sid, "teacher_assessments")


def verify_admin(log, sid):
    log.check("admin: sign-in succeeds", sign_in(sid, "admin@example.com", DEMO_PASSWORD))
    wait_for(
        sid,
        "return document.querySelector('.topnav-user-name')?.textContent.trim() === 'Suresh Rao'",
        timeout=15,
    )
    name = js(sid, "return document.querySelector('.topnav-user-name').textContent.trim();")
    log.check("admin: TopNav shows real name from /auth/me", name == "Suresh Rao", name)
    me_name = fetch_me_name(sid)
    log.check(
        "admin: in-page GET /auth/me returns the same name", me_name == name, f"me={me_name!r}"
    )
    nav = nav_labels(sid)
    log.check(
        "admin: navigation is Dashboard + Analytics only",
        nav == ["Dashboard", "Analytics"],
        str(nav),
    )
    eye = eyebrow(sid)
    log.check("admin: eyebrow marks the admin workspace", "Placement Admin workspace" in eye, eye)
    body = body_text(sid)
    log.check(
        "admin: institution view renders",
        "Review organization-wide progress, data coverage, and follow-up areas." in body,
    )
    stats = js(
        sid,
        "return [...document.querySelectorAll('.stat-card')]"
        ".map(c => c.textContent.replace(/\\s+/g, ' ').trim());",
    )
    joined = " | ".join(stats)
    log.check(
        "admin: aggregate stats show students, teachers, classrooms",
        any("student" in s.lower() for s in stats)
        and any("teacher" in s.lower() for s in stats)
        and any("classroom" in s.lower() for s in stats),
        joined,
    )
    student_stat = next((s for s in stats if "student" in s.lower()), "")
    log.check(
        "admin: small student cohort count shows not enough data yet",
        "Not enough data yet" in student_stat,
        student_stat,
    )
    log.check(
        "admin: scope stays aggregate — no student names on dashboard", "Rahul Sharma" not in body
    )
    shot(sid, "admin_dashboard")
    check_refresh(log, sid, "admin")
    log.check("admin: opens Career Readiness section", click_button(sid, "Career Readiness"))
    wait_for(sid, "return document.body.innerText.includes('Career Readiness and Skill Gaps')")
    body = body_text(sid)
    log.check(
        "admin: career aggregates respect the small-cohort threshold",
        "Career summaries are shown only for cohorts of at least five students." in body
        and "Not enough data yet. Career summaries are shown only when the five-student privacy threshold is met." in body,
    )
    log.check("admin: career aggregates contain no student names", "Rahul Sharma" not in body)
    log.check("admin: opens Analytics section", click_button(sid, "Analytics"))
    wait_for(
        sid, "return document.body.innerText.includes('Career readiness analytics')", timeout=10
    )
    body = body_text(sid)
    log.check("admin: analytics panel renders aggregates", "Career readiness analytics" in body)
    log.check("admin: analytics shows no individual student names", "Rahul Sharma" not in body)
    shot(sid, "admin_analytics")


@pytest.fixture
def browser_session():
    """One headless Firefox session per test (auto-closed)."""
    sid = start_session()
    try:
        yield sid
    finally:
        try:
            wd("DELETE", f"/session/{sid}")
        except Exception as exc:
            print(f"cleanup: {exc}")


def test_student_dashboard_journey(browser_session):
    """Student login, nav set, dashboard data, and teacher/admin RBAC blocks."""
    log = CheckLog()
    verify_student(log, browser_session)
    log.assert_all()


def test_teacher_dashboard_journey(browser_session):
    """Teacher login, assigned classroom, refresh cycle, and students roster."""
    log = CheckLog()
    verify_teacher(log, browser_session)
    log.assert_all()


def test_admin_dashboard_journey(browser_session):
    """Admin login, aggregate-only institution view, refresh, and analytics."""
    log = CheckLog()
    verify_admin(log, browser_session)
    log.assert_all()


def test_stale_token_auto_logout(browser_session):
    """401 auto-logout: a rejected JWT on refresh bounces the user to the landing page."""
    log = CheckLog()
    sid = browser_session
    log.check("stale token: sign-in succeeds", sign_in(sid, "rahul@example.com", DEMO_PASSWORD))
    wait_for(
        sid,
        "return document.querySelector('.topnav-user-name')?.textContent.trim() === 'Rahul Sharma'",
        timeout=15,
    )
    # The mount-time refresh disables the button while busy — wait for it to settle,
    # otherwise the click below is silently ignored and no 401 is ever issued.
    wait_for(
        sid,
        "const b = document.querySelector('.top-actions button.secondary');"
        "return b && !b.disabled;",
        timeout=15,
    )
    # Swap in a JWT the API must reject (tampered signature → 401), then trigger a request.
    js(
        sid,
        "localStorage.setItem('edugraph.access_token',"
        " 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.tampered-signature');",
    )
    button = find(sid, ".top-actions button.secondary")
    wd("POST", f"/session/{sid}/element/{button}/click", {})
    bounced = wait_for(sid, "return !!document.querySelector('.landing-header')", timeout=15)
    log.check("stale token: 401 auto-logs out to landing page", bounced)
    remaining = js(sid, "return localStorage.getItem('edugraph.access_token');")
    log.check("stale token: rejected token removed from storage", remaining is None, str(remaining))
    log.assert_all()


def test_ai_coach_ui_sends_question_and_shows_safe_provider_fallback(browser_session):
    """Exercise the actual Coach UI without ever issuing a real provider call."""
    if local_llm_key_configured():
        pytest.skip("provider key configured; browser test will not call the external LLM")
    log = CheckLog()
    sid = browser_session
    log.check(
        "AI Coach: student sign-in succeeds", sign_in(sid, "rahul@example.com", DEMO_PASSWORD)
    )
    log.check("AI Coach: opens Coach page", click_button(sid, "AI Coach"))
    log.check(
        "AI Coach: question input appears",
        wait_for(sid, "return !!document.querySelector('#ai-coach-question')"),
    )
    log.check(
        "AI Coach: suggested question submits", click_button(sid, "What should I learn first?")
    )
    failed_safely = wait_for(
        sid,
        "const e = document.querySelector('.ai-coach-error');"
        "return !!e && e.textContent.includes('Your skill analysis and learning recommendations are still available.');",
    )
    log.check("AI Coach: backend missing-key fallback is shown", failed_safely)
    question_visible = js(
        sid,
        "return document.querySelector('.ai-coach-log')?.innerText.includes('What should I learn first?');",
    )
    log.check("AI Coach: submitted question appears in conversation", question_visible)
    log.check(
        "AI Coach: no fabricated answer is rendered",
        not js(sid, "return !!document.querySelector('.ai-coach-message.is-coach');"),
    )
    log.check(
        "AI Coach: retry control appears",
        bool(js(sid, "return !!document.querySelector('.ai-coach-error button');")),
    )
    shot(sid, "ai_coach_unconfigured")
    log.assert_all()
