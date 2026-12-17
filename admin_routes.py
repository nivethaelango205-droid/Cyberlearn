"""
CyberLearn - Protected Admin Dashboard Blueprint (`/admin/...`)
----------------------------------------------------------------
Implements strict role-based administrator authentication and full PostgreSQL
management for Students, Courses, Lessons, Quizzes, Cyber Awareness Lab,
Student Reports, and Admin Settings.
"""

from __future__ import annotations

import base64
from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
from functools import wraps
import io
import json
import os
from pathlib import Path
import re
import time
import uuid

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from werkzeug.utils import secure_filename

from models import (
    Admin,
    AwarenessActivity,
    ChallengeAttempt,
    Course,
    CyberLesson,
    CyberLessonProgress,
    CyberModule,
    CyberQuizAttempt,
    CyberQuizQuestion,
    CyberUserXP,
    Lesson,
    PlatformSetting,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    Student,
    StudentProgress,
    StudyMaterial,
    db,
)


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
ALLOWED_MATERIAL_EXTS = {".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp", ".svg"}
MATERIAL_TYPES = ["Study Guide", "Cheat Sheet", "Checklist", "Reference", "Lab Handout"]
COURSE_CATEGORIES = [
    "Core Security",
    "Threat Awareness",
    "Identity & Access",
    "Network & Privacy",
    "Web & App Security",
    "Career & Operations",
]
COURSE_LEVELS = ["Beginner", "Intermediate", "Advanced"]

# Rate limiting for admin login attempts
_admin_failed_attempts: dict[str, list[float]] = defaultdict(list)
ADMIN_LOGIN_WINDOW_SECONDS = 300
ADMIN_LOGIN_MAX_ATTEMPTS = 5


def _admin_rate_key(email: str) -> str:
    ip = request.remote_addr or "local"
    return f"admin:{ip}:{email.lower()}"


def _is_admin_rate_limited(email: str) -> bool:
    key = _admin_rate_key(email)
    now = time.monotonic()
    recent = [ts for ts in _admin_failed_attempts[key] if now - ts < ADMIN_LOGIN_WINDOW_SECONDS]
    _admin_failed_attempts[key] = recent
    return len(recent) >= ADMIN_LOGIN_MAX_ATTEMPTS


def _record_admin_failure(email: str) -> None:
    _admin_failed_attempts[_admin_rate_key(email)].append(time.monotonic())


def _clear_admin_failures(email: str) -> None:
    _admin_failed_attempts.pop(_admin_rate_key(email), None)


def _is_db_ready() -> bool:
    uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
    return bool(current_app.config.get("DATABASE_CONFIGURED")) or uri.startswith("sqlite:")


def _slugify(raw: str) -> str:
    slug = SLUG_CLEAN_RE.sub("-", (raw or "").strip().lower()).strip("-")
    return slug or f"course-{uuid.uuid4().hex[:6]}"


def _save_uploaded_asset(file_storage, subdir: str, allowed_exts: set[str], label: str) -> str | None:
    """Safely store an uploaded static asset locally, or encode small images safely on read-only Vercel."""
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    filename = secure_filename(file_storage.filename)
    ext = Path(filename).suffix.lower()
    if ext not in allowed_exts:
        raise ValueError(f"{label} file type '{ext or 'unknown'}' is not allowed.")

    if os.getenv("VERCEL"):
        raw_bytes = file_storage.read()
        if ext in ALLOWED_IMAGE_EXTS and len(raw_bytes) <= 250 * 1024:
            mime_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".svg": "image/svg+xml",
            }
            encoded = base64.b64encode(raw_bytes).decode("ascii")
            return f"data:{mime_map[ext]};base64,{encoded}"
        raise ValueError(
            f"Vercel uses a read-only filesystem. Please provide an external HTTPS URL for {label} (or upload images under 250 KB)."
        )

    upload_dir = Path(current_app.root_path) / "static" / "uploads" / subdir
    upload_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:10]}_{filename}"
    file_storage.save(upload_dir / unique_name)
    return f"/static/uploads/{subdir}/{unique_name}"


def _save_thumbnail_upload(file_storage) -> str | None:
    """Safely save uploaded course thumbnail into `static/uploads/courses/`."""
    return _save_uploaded_asset(file_storage, "courses", ALLOWED_IMAGE_EXTS, "Thumbnail")


def admin_required(view_func):
    """Protect every admin route strictly with server-side RBAC."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("Please log in with an authorized administrator account.", "warning")
            return redirect(url_for("admin.login", next=request.path))

        is_admin = (
            getattr(current_user, "is_admin_account", False)
            and session.get("auth_role") == "admin"
            and current_user.is_active
        )
        if not is_admin:
            return render_template("admin/access_denied.html"), 403

        return view_func(*args, **kwargs)

    return wrapped


# ==============================================================================
# Admin Authentication (No Public Admin Registration)
# ==============================================================================

@admin_bp.route("")
def root_redirect():
    if current_user.is_authenticated and getattr(current_user, "is_admin_account", False):
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("admin.login"))


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Dedicated administrator login verified against Neon PostgreSQL `admins` table."""
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin_account", False) and session.get("auth_role") == "admin":
            return redirect(url_for("admin.dashboard"))
        return render_template("admin/access_denied.html"), 403

    errors: dict[str, str] = {}
    email_value = ""
    next_url = request.args.get("next", "")

    if request.method == "POST":
        email_value = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember_me"))
        next_url = request.form.get("next", "")

        if not email_value or not EMAIL_REGEX.match(email_value):
            errors["email"] = "Enter a valid administrator email address."
        if not password:
            errors["password"] = "Password is required."

        if not errors:
            if _is_admin_rate_limited(email_value):
                flash("Too many failed admin login attempts. Please wait a few minutes.", "error")
            elif not _is_db_ready():
                flash("PostgreSQL database is not configured yet.", "error")
            else:
                try:
                    try:
                        admin = Admin.query.filter(func.lower(Admin.email) == email_value).first()
                    except OperationalError:
                        db.session.rollback()
                        admin = Admin.query.filter(func.lower(Admin.email) == email_value).first()

                    if admin and admin.is_active and admin.check_password(password):
                        _clear_admin_failures(email_value)
                        admin.last_login_at = datetime.now(timezone.utc)
                        db.session.commit()

                        session.clear()
                        g.pop("csrf_token", None)
                        generate_csrf()
                        session["auth_role"] = "admin"
                        login_user(admin, remember=remember)

                        flash(f"Welcome, {admin.full_name}. Administrator session active.", "success")
                        if next_url and next_url.startswith("/admin") and not next_url.startswith("//"):
                            return redirect(next_url)
                        return redirect(url_for("admin.dashboard"))

                    _record_admin_failure(email_value)
                    if Admin.query.count() == 0:
                        flash(
                            "No administrator account exists yet. Run `python create_admin.py` to create your first admin account.",
                            "error",
                        )
                    else:
                        flash("Invalid administrator credentials.", "error")
                except SQLAlchemyError:
                    db.session.rollback()
                    flash("Database error while verifying administrator credentials.", "error")

    return render_template("admin/login.html", errors=errors, email_value=email_value, next_url=next_url)


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    """Terminate the administrator session cleanly."""
    logout_user()
    session.clear()
    g.pop("csrf_token", None)
    flash("Administrator signed out securely.", "success")
    return redirect(url_for("admin.login"))


# ==============================================================================
# Admin Dashboard Overview (100% Real PostgreSQL Data)
# ==============================================================================

@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    """Executive overview built strictly from live PostgreSQL queries."""
    total_students = Student.query.count()
    active_students = Student.query.filter_by(is_active=True).count()
    total_courses = Course.query.count()
    published_courses = Course.query.filter_by(is_published=True).count()
    hub_lessons_count = Lesson.query.count()
    domain_lessons_count = CyberLesson.query.count()
    total_lessons = hub_lessons_count + domain_lessons_count

    total_quizzes = Quiz.query.count()
    total_questions = QuizQuestion.query.count() + CyberQuizQuestion.query.count()

    hub_attempts = QuizAttempt.query.all()
    cyber_attempts = CyberQuizAttempt.query.all()
    all_pcts = [a.percentage for a in hub_attempts] + [a.percentage for a in cyber_attempts]
    avg_quiz_score = round(sum(all_pcts) / len(all_pcts), 1) if all_pcts else None

    recent_students = Student.query.order_by(Student.created_at.desc()).limit(6).all()

    # Build real chronological activity stream
    student_names = {s.id: s.full_name for s in Student.query.with_entities(Student.id, Student.full_name).all()}
    lesson_titles = {l.id: l.title for l in Lesson.query.with_entities(Lesson.id, Lesson.title).all()}

    activities = []
    for prog in StudentProgress.query.order_by(StudentProgress.completed_at.desc()).limit(10).all():
        if prog.completed_at:
            activities.append(
                {
                    "timestamp": prog.completed_at,
                    "student_name": student_names.get(prog.student_id, f"Student #{prog.student_id}"),
                    "action": "Completed Lesson",
                    "target": lesson_titles.get(prog.lesson_id, f"Lesson #{prog.lesson_id}"),
                    "badge": "100%",
                }
            )
    for qa in QuizAttempt.query.order_by(QuizAttempt.attempted_at.desc()).limit(10).all():
        activities.append(
            {
                "timestamp": qa.attempted_at,
                "student_name": student_names.get(qa.student_id, f"Student #{qa.student_id}"),
                "action": "Hub Quiz",
                "target": f"{qa.topic} ({qa.score}/{qa.total_questions})",
                "badge": f"{qa.percentage}%",
            }
        )
    for cqa in CyberQuizAttempt.query.order_by(CyberQuizAttempt.attempted_at.desc()).limit(10).all():
        activities.append(
            {
                "timestamp": cqa.attempted_at,
                "student_name": student_names.get(cqa.student_id, f"Student #{cqa.student_id}"),
                "action": f"Domain Quiz ({cqa.scope})",
                "target": f"{cqa.score}/{cqa.total_questions}",
                "badge": f"{cqa.percentage}%",
            }
        )
    for ca in ChallengeAttempt.query.order_by(ChallengeAttempt.attempted_at.desc()).limit(10).all():
        activities.append(
            {
                "timestamp": ca.attempted_at,
                "student_name": student_names.get(ca.student_id, f"Student #{ca.student_id}"),
                "action": ca.challenge_type,
                "target": f"{ca.score}/{ca.total_questions} cases",
                "badge": f"{ca.percentage}%",
            }
        )

    def _ts_key(item: dict) -> datetime:
        ts = item["timestamp"]
        return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts

    activities.sort(key=_ts_key, reverse=True)

    # Course engagement breakdown from DB
    course_stats = []
    for c in Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all():
        c_lesson_ids = [l.id for l in c.lessons]
        completions = (
            StudentProgress.query.filter(
                StudentProgress.lesson_id.in_(c_lesson_ids),
                StudentProgress.completion_status == "completed",
            ).count()
            if c_lesson_ids
            else 0
        )
        possible = max(1, len(c_lesson_ids) * max(1, total_students))
        engagement_pct = min(100, round((completions / possible) * 100)) if c_lesson_ids and total_students else 0
        course_stats.append(
            {
                "course": c,
                "lesson_count": len(c_lesson_ids),
                "completions": completions,
                "engagement_pct": engagement_pct,
            }
        )

    stats = {
        "total_students": total_students,
        "active_students": active_students,
        "inactive_students": total_students - active_students,
        "total_courses": total_courses,
        "published_courses": published_courses,
        "total_lessons": total_lessons,
        "hub_lessons_count": hub_lessons_count,
        "domain_lessons_count": domain_lessons_count,
        "total_quizzes": total_quizzes,
        "total_questions": total_questions,
        "total_quiz_attempts": len(all_pcts),
        "avg_quiz_score": avg_quiz_score,
        "awareness_cases_count": AwarenessActivity.query.count(),
        "materials_count": StudyMaterial.query.count(),
    }

    return render_template(
        "admin/dashboard.html",
        active_nav="dashboard",
        stats=stats,
        recent_students=recent_students,
        recent_activities=activities[:10],
        course_stats=course_stats,
    )


# ==============================================================================
# Student Management
# ==============================================================================

def _build_registration_analytics() -> dict:
    """Compute real registration counts, daily/monthly series, and cumulative totals from PostgreSQL."""
    now_utc = datetime.now(timezone.utc)
    today_date = now_utc.date()
    start_of_today = datetime(today_date.year, today_date.month, today_date.day, tzinfo=timezone.utc)
    start_of_month = datetime(today_date.year, today_date.month, 1, tzinfo=timezone.utc)

    all_students = Student.query.order_by(Student.created_at.asc()).all()
    total_students = len(all_students)
    active_students = sum(1 for s in all_students if s.is_active)
    inactive_students = total_students - active_students

    def _aware(dt: datetime) -> datetime:
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt

    new_today = sum(1 for s in all_students if _aware(s.created_at) >= start_of_today)
    new_this_month = sum(1 for s in all_students if _aware(s.created_at) >= start_of_month)

    # Last 14 days series
    day_counts: dict[str, int] = {}
    for offset in range(13, -1, -1):
        d = (today_date - timedelta(days=offset)).isoformat()
        day_counts[d] = 0
    for s in all_students:
        d_str = _aware(s.created_at).date().isoformat()
        if d_str in day_counts:
            day_counts[d_str] += 1

    max_day = max(day_counts.values(), default=0) or 1
    daily_series = [
        {
            "label": day_str[5:],
            "full_date": day_str,
            "count": cnt,
            "pct": round((cnt / max_day) * 100) if cnt else 0,
        }
        for day_str, cnt in day_counts.items()
    ]

    # Last 6 months series + cumulative registrations over time
    month_keys: list[str] = []
    yr, mo = today_date.year, today_date.month
    for _ in range(6):
        month_keys.append(f"{yr:04d}-{mo:02d}")
        mo -= 1
        if mo == 0:
            mo = 12
            yr -= 1
    month_keys.reverse()

    month_counts = {k: 0 for k in month_keys}
    for s in all_students:
        mk = _aware(s.created_at).strftime("%Y-%m")
        if mk in month_counts:
            month_counts[mk] += 1

    max_month = max(month_counts.values(), default=0) or 1
    prior_total = sum(1 for s in all_students if _aware(s.created_at).strftime("%Y-%m") < month_keys[0])
    running = prior_total
    monthly_series = []
    for mk in month_keys:
        cnt = month_counts[mk]
        running += cnt
        monthly_series.append(
            {
                "label": mk,
                "count": cnt,
                "pct": round((cnt / max_month) * 100) if cnt else 0,
                "cumulative": running,
                "cum_pct": round((running / total_students) * 100) if total_students else 0,
            }
        )

    recent_registrations = list(reversed(all_students[-5:]))
    return {
        "total_students": total_students,
        "active_students": active_students,
        "inactive_students": inactive_students,
        "new_today": new_today,
        "new_this_month": new_this_month,
        "daily_series": daily_series,
        "monthly_series": monthly_series,
        "recent_registrations": recent_registrations,
    }


@admin_bp.route("/students")
@admin_required
def students_list():
    """Search, filter, sort, paginate, inspect, and activate/deactivate registered students."""
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "all").strip().lower()
    reg_date = request.args.get("reg_date", "").strip()
    sort_dir = request.args.get("sort", "newest").strip().lower()
    page = max(1, request.args.get("page", 1, type=int) or 1)
    per_page = 10

    query = Student.query
    if q:
        like_pat = f"%{q}%"
        query = query.filter(
            or_(
                Student.full_name.ilike(like_pat),
                Student.email.ilike(like_pat),
            )
        )
    if status_filter == "active":
        query = query.filter(Student.is_active.is_(True))
    elif status_filter == "inactive":
        query = query.filter(Student.is_active.is_(False))

    if reg_date:
        try:
            parsed_day = datetime.strptime(reg_date, "%Y-%m-%d").date()
            day_start = datetime(parsed_day.year, parsed_day.month, parsed_day.day, tzinfo=timezone.utc)
            day_end = day_start + timedelta(days=1)
            query = query.filter(Student.created_at >= day_start, Student.created_at < day_end)
        except ValueError:
            reg_date = ""
            flash("Invalid registration date format. Use YYYY-MM-DD.", "warning")

    if sort_dir == "oldest":
        query = query.order_by(Student.created_at.asc(), Student.id.asc())
    else:
        sort_dir = "newest"
        query = query.order_by(Student.created_at.desc(), Student.id.desc())

    total_filtered = query.count()
    total_pages = max(1, (total_filtered + per_page - 1) // per_page)
    page = min(page, total_pages)
    students = query.offset((page - 1) * per_page).limit(per_page).all()

    total_hub_lessons = Lesson.query.filter_by(is_published=True).count()
    published_courses_count = Course.query.filter_by(is_published=True).count()
    lesson_denom = max(1, total_hub_lessons)

    student_rows = []
    for st in students:
        completed_count = StudentProgress.query.filter_by(
            student_id=st.id,
            completion_status="completed",
        ).count()
        hub_attempts = QuizAttempt.query.filter_by(student_id=st.id).all()
        domain_attempts = CyberQuizAttempt.query.filter_by(student_id=st.id).all()
        all_pcts = [a.percentage for a in hub_attempts] + [a.percentage for a in domain_attempts]
        avg_score = round(sum(all_pcts) / len(all_pcts), 1) if all_pcts else None
        student_rows.append(
            {
                "student": st,
                "courses_enrolled": published_courses_count,
                "completed_lessons": completed_count,
                "progress_pct": round((completed_count / lesson_denom) * 100, 1) if total_hub_lessons else 0.0,
                "quiz_count": len(all_pcts),
                "avg_score": avg_score,
            }
        )

    analytics = _build_registration_analytics()

    return render_template(
        "admin/students.html",
        active_nav="students",
        student_rows=student_rows,
        analytics=analytics,
        search_q=q,
        status_filter=status_filter,
        reg_date=reg_date,
        sort_dir=sort_dir,
        page=page,
        total_pages=total_pages,
        total_filtered=total_filtered,
        total_hub_lessons=total_hub_lessons,
    )


@admin_bp.route("/students/<int:student_id>")
@admin_required
def student_detail(student_id: int):
    """View a student's profile, enrolled courses, learning progress, quiz scores, and recent activity."""
    student = db.session.get(Student, student_id)
    if student is None:
        flash("Student record not found.", "warning")
        return redirect(url_for("admin.students_list"))

    all_lessons = Lesson.query.filter_by(is_published=True).order_by(Lesson.id.asc()).all()
    progress_rows = StudentProgress.query.filter_by(student_id=student.id, completion_status="completed").all()
    completed_ids = {p.lesson_id for p in progress_rows}

    published_courses = Course.query.filter_by(is_published=True).order_by(Course.sort_order.asc(), Course.id.asc()).all()
    enrolled_courses = []
    for c in published_courses:
        c_lessons = [l for l in c.lessons if l.is_published]
        c_done = sum(1 for l in c_lessons if l.id in completed_ids)
        c_pct = round((c_done / len(c_lessons)) * 100, 1) if c_lessons else 0.0
        enrolled_courses.append(
            {
                "course": c,
                "completed_lessons": c_done,
                "total_lessons": len(c_lessons),
                "progress_pct": c_pct,
            }
        )

    quiz_attempts = QuizAttempt.query.filter_by(student_id=student.id).order_by(QuizAttempt.attempted_at.desc()).all()
    challenge_attempts = ChallengeAttempt.query.filter_by(student_id=student.id).order_by(ChallengeAttempt.attempted_at.desc()).all()
    cyber_xp = CyberUserXP.query.filter_by(student_id=student.id).first()
    cyber_completed_count = CyberLessonProgress.query.filter_by(student_id=student.id, completed=True).count()
    cyber_quiz_attempts = CyberQuizAttempt.query.filter_by(student_id=student.id).order_by(CyberQuizAttempt.attempted_at.desc()).limit(10).all()

    all_scores = [a.percentage for a in quiz_attempts] + [a.percentage for a in cyber_quiz_attempts]
    avg_quiz_score = round(sum(all_scores) / len(all_scores), 1) if all_scores else None
    overall_progress_pct = round((len(completed_ids) / len(all_lessons)) * 100, 1) if all_lessons else 0.0

    # Build chronological recent learning activity for this student
    recent_activity = []
    for p in progress_rows:
        if p.completed_at:
            recent_activity.append(
                {
                    "timestamp": p.completed_at,
                    "kind": "Lesson Completed",
                    "detail": p.lesson.title if p.lesson else f"Lesson #{p.lesson_id}",
                    "outcome": "100%",
                }
            )
    for qa in quiz_attempts:
        recent_activity.append(
            {
                "timestamp": qa.attempted_at,
                "kind": "Quiz Attempt",
                "detail": f"{qa.topic} ({qa.score}/{qa.total_questions})",
                "outcome": f"{qa.percentage}%",
            }
        )
    for ca in challenge_attempts:
        recent_activity.append(
            {
                "timestamp": ca.attempted_at,
                "kind": ca.challenge_type,
                "detail": f"Scored {ca.score}/{ca.total_questions} cases",
                "outcome": f"{ca.percentage}%",
            }
        )

    def _ts_sort(item: dict) -> datetime:
        ts = item["timestamp"]
        return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts

    recent_activity.sort(key=_ts_sort, reverse=True)

    return render_template(
        "admin/student_detail.html",
        active_nav="students",
        student=student,
        all_lessons=all_lessons,
        completed_ids=completed_ids,
        enrolled_courses=enrolled_courses,
        overall_progress_pct=overall_progress_pct,
        total_quiz_attempts=len(quiz_attempts) + CyberQuizAttempt.query.filter_by(student_id=student.id).count(),
        avg_quiz_score=avg_quiz_score,
        quiz_attempts=quiz_attempts,
        challenge_attempts=challenge_attempts,
        cyber_xp=cyber_xp,
        cyber_completed_count=cyber_completed_count,
        cyber_quiz_attempts=cyber_quiz_attempts,
        recent_activity=recent_activity[:12],
    )


@admin_bp.route("/students/<int:student_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_student_status(student_id: int):
    """Activate or deactivate a student account."""
    student = db.session.get(Student, student_id)
    if student is None:
        flash("Student not found.", "warning")
        return redirect(url_for("admin.students_list"))

    try:
        student.is_active = not bool(student.is_active)
        student.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        state_word = "activated" if student.is_active else "deactivated"
        flash(f"Student account '{student.full_name}' has been {state_word}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update student account status.", "error")

    return redirect(request.referrer or url_for("admin.students_list"))


@admin_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@admin_required
def delete_student(student_id: int):
    """Delete a student account only when explicit confirmation is submitted."""
    if request.form.get("confirm_delete") != "yes":
        flash("Account deletion requires explicit confirmation.", "warning")
        return redirect(url_for("admin.students_list"))

    student = db.session.get(Student, student_id)
    if student is None:
        flash("Student not found.", "warning")
        return redirect(url_for("admin.students_list"))

    try:
        name = student.full_name
        db.session.delete(student)
        db.session.commit()
        flash(f"Deleted student account '{name}' and associated records.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete student record.", "error")

    return redirect(url_for("admin.students_list"))


# ==============================================================================
# Course Management
# ==============================================================================

@admin_bp.route("/courses")
@admin_required
def courses_list():
    """List and manage cybersecurity courses, categories, thumbnails, and publish status."""
    category_filter = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()

    query = Course.query
    if category_filter:
        query = query.filter_by(category=category_filter)
    if q:
        query = query.filter(or_(Course.title.ilike(f"%{q}%"), Course.description.ilike(f"%{q}%")))

    courses = query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    return render_template(
        "admin/courses.html",
        active_nav="courses",
        courses=courses,
        categories=COURSE_CATEGORIES,
        levels=COURSE_LEVELS,
        selected_category=category_filter,
        search_q=q,
    )


@admin_bp.route("/courses/create", methods=["POST"])
@admin_required
def create_course():
    """Create a new cybersecurity course with optional safe image thumbnail upload."""
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "Core Security").strip()
    level = request.form.get("level", "Beginner").strip()
    description = request.form.get("description", "").strip()
    thumb_url = request.form.get("thumbnail_url", "").strip()
    is_published = bool(request.form.get("is_published"))

    if not title or len(title) < 3:
        flash("Course title must be at least 3 characters long.", "error")
        return redirect(url_for("admin.courses_list"))
    if not description or len(description) < 10:
        flash("Course description must be at least 10 characters long.", "error")
        return redirect(url_for("admin.courses_list"))

    try:
        uploaded = _save_thumbnail_upload(request.files.get("thumbnail_file"))
        if uploaded:
            thumb_url = uploaded
        elif not thumb_url:
            thumb_url = "/static/images/hero-edtech-platform.svg"

        slug = _slugify(title)
        if Course.query.filter_by(slug=slug).first():
            slug = f"{slug}-{uuid.uuid4().hex[:4]}"

        next_order = (db.session.query(func.max(Course.sort_order)).scalar() or 0) + 1
        course = Course(
            title=title,
            slug=slug,
            category=category or "Core Security",
            level=level if level in COURSE_LEVELS else "Beginner",
            description=description,
            thumbnail_url=thumb_url,
            is_published=is_published,
            sort_order=next_order,
        )
        db.session.add(course)
        db.session.commit()
        flash(f"Course '{course.title}' created successfully.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    except IntegrityError:
        db.session.rollback()
        flash("A course with that title already exists.", "error")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while creating course.", "error")

    return redirect(url_for("admin.courses_list"))


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_course(course_id: int):
    """Edit course metadata, category, thumbnail, description, and publish state."""
    course = db.session.get(Course, course_id)
    if course is None:
        flash("Course not found.", "warning")
        return redirect(url_for("admin.courses_list"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "Core Security").strip()
        level = request.form.get("level", "Beginner").strip()
        description = request.form.get("description", "").strip()
        thumb_url = request.form.get("thumbnail_url", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not title or not description:
            flash("Title and description are required.", "error")
        else:
            try:
                uploaded = _save_thumbnail_upload(request.files.get("thumbnail_file"))
                if uploaded:
                    course.thumbnail_url = uploaded
                elif thumb_url:
                    course.thumbnail_url = thumb_url

                course.title = title
                course.category = category or "Core Security"
                course.level = level if level in COURSE_LEVELS else "Beginner"
                course.description = description
                course.is_published = is_published
                course.updated_at = datetime.now(timezone.utc)
                db.session.commit()
                flash(f"Updated course '{course.title}'.", "success")
                return redirect(url_for("admin.courses_list"))
            except ValueError as exc:
                flash(str(exc), "error")
            except IntegrityError:
                db.session.rollback()
                flash("Another course already uses that title.", "error")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while updating course.", "error")

    return render_template(
        "admin/course_edit.html",
        active_nav="courses",
        course=course,
        categories=COURSE_CATEGORIES,
        levels=COURSE_LEVELS,
    )


@admin_bp.route("/courses/<int:course_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_course_publish(course_id: int):
    course = db.session.get(Course, course_id)
    if course is None:
        flash("Course not found.", "warning")
        return redirect(url_for("admin.courses_list"))
    try:
        course.is_published = not bool(course.is_published)
        db.session.commit()
        state = "published" if course.is_published else "unpublished"
        flash(f"Course '{course.title}' {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update publish state.", "error")
    return redirect(url_for("admin.courses_list"))


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@admin_required
def delete_course(course_id: int):
    if request.form.get("confirm_delete") != "yes":
        flash("Course deletion requires confirmation.", "warning")
        return redirect(url_for("admin.courses_list"))
    course = db.session.get(Course, course_id)
    if course is None:
        flash("Course not found.", "warning")
        return redirect(url_for("admin.courses_list"))
    try:
        for lesson in course.lessons:
            lesson.course_id = None
        for quiz in course.quizzes:
            quiz.course_id = None
        title = course.title
        db.session.delete(course)
        db.session.commit()
        flash(f"Deleted course '{title}'. Linked lessons were preserved.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete course.", "error")
    return redirect(url_for("admin.courses_list"))


# ==============================================================================
# Lesson Management & Live Preview
# ==============================================================================

def _serialize_lesson_sections(
    description: str,
    introduction: str,
    explanation: str,
    tips_text: str,
    points_text: str,
    existing: dict | None = None,
) -> str:
    base = dict(existing or {})
    tips = [line.strip() for line in (tips_text or "").splitlines() if line.strip()]
    points = [line.strip() for line in (points_text or "").splitlines() if line.strip()]
    base["introduction"] = introduction.strip() or description
    base["explanation"] = explanation.strip() or description
    base["safety_tips"] = tips if tips else base.get("safety_tips", [])
    base["key_points"] = points if points else base.get("key_points", [])
    base.setdefault("objectives", [])
    base.setdefault("examples", [])
    return json.dumps(base)


@admin_bp.route("/lessons")
@admin_required
def lessons_list():
    """Manage lessons grouped by course, publish state, search, and live preview."""
    course_filter = request.args.get("course_id", "").strip()
    q = request.args.get("q", "").strip()

    query = Lesson.query
    if course_filter.isdigit():
        query = query.filter_by(course_id=int(course_filter))
    if q:
        query = query.filter(or_(Lesson.title.ilike(f"%{q}%"), Lesson.topic.ilike(f"%{q}%")))

    lessons = query.order_by(Lesson.id.asc()).all()
    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    cyber_modules = CyberModule.query.order_by(CyberModule.module_number.asc()).all()

    return render_template(
        "admin/lessons.html",
        active_nav="lessons",
        lessons=lessons,
        courses=courses,
        cyber_modules=cyber_modules,
        selected_course_id=course_filter,
        search_q=q,
    )


@admin_bp.route("/lessons/create", methods=["GET", "POST"])
@admin_required
def create_lesson():
    """Create a structured cybersecurity lesson assigned to a course."""
    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        topic = request.form.get("topic", "").strip()
        course_id_raw = request.form.get("course_id", "").strip()
        difficulty = request.form.get("difficulty", "Beginner").strip()
        est_minutes_raw = request.form.get("estimated_minutes", "15").strip()
        description = request.form.get("description", "").strip()
        introduction = request.form.get("introduction", "").strip()
        explanation = request.form.get("explanation", "").strip()
        tips_text = request.form.get("safety_tips", "").strip()
        points_text = request.form.get("key_points", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not title or not topic or not description:
            flash("Title, topic, and description are required.", "error")
        else:
            try:
                est_minutes = max(3, min(180, int(est_minutes_raw or 15)))
            except ValueError:
                est_minutes = 15

            course_id = int(course_id_raw) if course_id_raw.isdigit() else None
            content_json = _serialize_lesson_sections(
                description, introduction, explanation, tips_text, points_text
            )
            try:
                lesson = Lesson(
                    title=title,
                    topic=topic,
                    course_id=course_id,
                    difficulty=difficulty if difficulty in COURSE_LEVELS else "Beginner",
                    estimated_minutes=est_minutes,
                    description=description,
                    lesson_content=content_json,
                    is_published=is_published,
                )
                db.session.add(lesson)
                db.session.commit()
                flash(f"Lesson '{lesson.title}' saved.", "success")
                return redirect(url_for("admin.lessons_list"))
            except IntegrityError:
                db.session.rollback()
                flash("A lesson with that title already exists.", "error")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while saving lesson.", "error")

    return render_template(
        "admin/lesson_form.html",
        active_nav="lessons",
        lesson=None,
        sections={"introduction": "", "explanation": "", "safety_tips": [], "key_points": []},
        courses=courses,
        levels=COURSE_LEVELS,
    )


@admin_bp.route("/lessons/<int:lesson_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_lesson(lesson_id: int):
    """Edit lesson content, course assignment, and publish status."""
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("admin.lessons_list"))

    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    sections = lesson.get_sections()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        topic = request.form.get("topic", "").strip()
        course_id_raw = request.form.get("course_id", "").strip()
        difficulty = request.form.get("difficulty", "Beginner").strip()
        est_minutes_raw = request.form.get("estimated_minutes", "15").strip()
        description = request.form.get("description", "").strip()
        introduction = request.form.get("introduction", "").strip()
        explanation = request.form.get("explanation", "").strip()
        tips_text = request.form.get("safety_tips", "").strip()
        points_text = request.form.get("key_points", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not title or not topic or not description:
            flash("Title, topic, and description are required.", "error")
        else:
            try:
                lesson.estimated_minutes = max(3, min(180, int(est_minutes_raw or 15)))
            except ValueError:
                lesson.estimated_minutes = 15

            try:
                lesson.title = title
                lesson.topic = topic
                lesson.course_id = int(course_id_raw) if course_id_raw.isdigit() else None
                lesson.difficulty = difficulty if difficulty in COURSE_LEVELS else "Beginner"
                lesson.description = description
                lesson.lesson_content = _serialize_lesson_sections(
                    description, introduction, explanation, tips_text, points_text, existing=sections
                )
                lesson.is_published = is_published
                db.session.commit()
                flash(f"Updated lesson '{lesson.title}'.", "success")
                return redirect(url_for("admin.lessons_list"))
            except IntegrityError:
                db.session.rollback()
                flash("Another lesson already uses that title.", "error")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while updating lesson.", "error")

    return render_template(
        "admin/lesson_form.html",
        active_nav="lessons",
        lesson=lesson,
        sections=sections,
        courses=courses,
        levels=COURSE_LEVELS,
    )


@admin_bp.route("/lessons/<int:lesson_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_lesson_publish(lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("admin.lessons_list"))
    try:
        lesson.is_published = not bool(lesson.is_published)
        db.session.commit()
        state = "published" if lesson.is_published else "unpublished"
        flash(f"Lesson '{lesson.title}' {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update lesson status.", "error")
    return redirect(url_for("admin.lessons_list"))


@admin_bp.route("/lessons/<int:lesson_id>/preview")
@admin_required
def preview_lesson(lesson_id: int):
    """Preview any lesson (including unpublished drafts) before publishing."""
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("admin.lessons_list"))
    return render_template(
        "admin/lesson_preview.html",
        active_nav="lessons",
        lesson=lesson,
        sections=lesson.get_sections(),
    )


@admin_bp.route("/lessons/<int:lesson_id>/delete", methods=["POST"])
@admin_required
def delete_lesson(lesson_id: int):
    if request.form.get("confirm_delete") != "yes":
        flash("Lesson deletion requires confirmation.", "warning")
        return redirect(url_for("admin.lessons_list"))
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("admin.lessons_list"))
    try:
        title = lesson.title
        db.session.delete(lesson)
        db.session.commit()
        flash(f"Deleted lesson '{title}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete lesson.", "error")
    return redirect(url_for("admin.lessons_list"))


# ==============================================================================
# Quiz Management
# ==============================================================================

@admin_bp.route("/quizzes")
@admin_required
def quizzes_list():
    """Manage quizzes, instructions, question banks, and inspect student quiz results."""
    quizzes = Quiz.query.order_by(Quiz.id.asc()).all()
    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    lessons = Lesson.query.order_by(Lesson.id.asc()).all()
    recent_results = (
        db.session.query(QuizAttempt, Student)
        .join(Student, QuizAttempt.student_id == Student.id)
        .order_by(QuizAttempt.attempted_at.desc())
        .limit(25)
        .all()
    )
    return render_template(
        "admin/quizzes.html",
        active_nav="quizzes",
        quizzes=quizzes,
        courses=courses,
        lessons=lessons,
        recent_results=recent_results,
    )


@admin_bp.route("/quizzes/create", methods=["POST"])
@admin_required
def create_quiz():
    """Create a new quiz with custom instructions."""
    title = request.form.get("title", "").strip()
    topic = request.form.get("topic", "").strip()
    course_id_raw = request.form.get("course_id", "").strip()
    lesson_id_raw = request.form.get("lesson_id", "").strip()
    instructions = request.form.get("instructions", "").strip()
    is_published = bool(request.form.get("is_published"))

    if not title or not topic:
        flash("Quiz title and topic are required.", "error")
        return redirect(url_for("admin.quizzes_list"))

    try:
        quiz = Quiz(
            title=title,
            topic=topic,
            course_id=int(course_id_raw) if course_id_raw.isdigit() else None,
            lesson_id=int(lesson_id_raw) if lesson_id_raw.isdigit() else None,
            instructions=instructions or "Answer every multiple-choice question carefully before submitting.",
            is_published=is_published,
        )
        db.session.add(quiz)
        db.session.commit()
        flash(f"Quiz '{quiz.title}' created. Add questions below.", "success")
        return redirect(url_for("admin.quiz_detail", quiz_id=quiz.id))
    except IntegrityError:
        db.session.rollback()
        flash("A quiz with that title already exists.", "error")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while creating quiz.", "error")
    return redirect(url_for("admin.quizzes_list"))


@admin_bp.route("/quizzes/<int:quiz_id>", methods=["GET", "POST"])
@admin_required
def quiz_detail(quiz_id: int):
    """Manage a specific quiz: instructions, 4-option MCQs, and student results."""
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        flash("Quiz not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        topic = request.form.get("topic", "").strip()
        instructions = request.form.get("instructions", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not title or not topic:
            flash("Quiz title and topic cannot be empty.", "error")
        else:
            try:
                quiz.title = title
                quiz.topic = topic
                quiz.instructions = instructions or quiz.instructions
                quiz.is_published = is_published
                db.session.commit()
                flash("Quiz details updated.", "success")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Unable to update quiz details.", "error")

    attempt_filter = (
        or_(QuizAttempt.quiz_id == quiz.id, QuizAttempt.lesson_id == quiz.lesson_id)
        if quiz.lesson_id
        else (QuizAttempt.quiz_id == quiz.id)
    )
    results = (
        db.session.query(QuizAttempt, Student)
        .join(Student, QuizAttempt.student_id == Student.id)
        .filter(attempt_filter)
        .order_by(QuizAttempt.attempted_at.desc())
        .all()
    )

    return render_template(
        "admin/quiz_detail.html",
        active_nav="quizzes",
        quiz=quiz,
        questions=quiz.questions,
        results=results,
    )


@admin_bp.route("/quizzes/<int:quiz_id>/questions/add", methods=["POST"])
@admin_required
def add_quiz_question(quiz_id: int):
    """Add a 4-option multiple-choice question to a quiz."""
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        flash("Quiz not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))

    question_text = request.form.get("question", "").strip()
    option_a = request.form.get("option_a", "").strip()
    option_b = request.form.get("option_b", "").strip()
    option_c = request.form.get("option_c", "").strip()
    option_d = request.form.get("option_d", "").strip()
    correct_answer = request.form.get("correct_answer", "").strip().upper()
    explanation = request.form.get("explanation", "").strip()

    if not all([question_text, option_a, option_b, option_c, option_d, explanation]) or correct_answer not in ("A", "B", "C", "D"):
        flash("All question fields, four answer options, a valid correct choice (A-D), and an explanation are required.", "error")
        return redirect(url_for("admin.quiz_detail", quiz_id=quiz.id))

    try:
        q = QuizQuestion(
            lesson_id=quiz.lesson_id,
            quiz_id=quiz.id,
            topic=quiz.topic,
            question=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_answer=correct_answer,
            explanation=explanation,
        )
        db.session.add(q)
        db.session.commit()
        flash("Added multiple-choice question to quiz.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("A question with that exact wording already exists under this topic.", "error")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while adding question.", "error")

    return redirect(url_for("admin.quiz_detail", quiz_id=quiz.id))


@admin_bp.route("/quizzes/questions/<int:question_id>/edit", methods=["POST"])
@admin_required
def edit_quiz_question(question_id: int):
    """Edit an existing quiz question cleanly."""
    q = db.session.get(QuizQuestion, question_id)
    if q is None:
        flash("Question not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))

    question_text = request.form.get("question", "").strip()
    option_a = request.form.get("option_a", "").strip()
    option_b = request.form.get("option_b", "").strip()
    option_c = request.form.get("option_c", "").strip()
    option_d = request.form.get("option_d", "").strip()
    correct_answer = request.form.get("correct_answer", "").strip().upper()
    explanation = request.form.get("explanation", "").strip()

    if not all([question_text, option_a, option_b, option_c, option_d, explanation]) or correct_answer not in ("A", "B", "C", "D"):
        flash("Invalid question fields provided.", "error")
    else:
        try:
            q.question = question_text
            q.option_a = option_a
            q.option_b = option_b
            q.option_c = option_c
            q.option_d = option_d
            q.correct_answer = correct_answer
            q.explanation = explanation
            db.session.commit()
            flash("Question updated successfully.", "success")
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to update question.", "error")

    return redirect(url_for("admin.quiz_detail", quiz_id=q.quiz_id) if q.quiz_id else url_for("admin.quizzes_list"))


@admin_bp.route("/quizzes/questions/<int:question_id>/delete", methods=["POST"])
@admin_required
def delete_quiz_question(question_id: int):
    q = db.session.get(QuizQuestion, question_id)
    if q is None:
        flash("Question not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))
    parent_quiz_id = q.quiz_id
    try:
        db.session.delete(q)
        db.session.commit()
        flash("Question deleted from bank.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete question.", "error")
    return redirect(url_for("admin.quiz_detail", quiz_id=parent_quiz_id) if parent_quiz_id else url_for("admin.quizzes_list"))


@admin_bp.route("/quizzes/<int:quiz_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_quiz_publish(quiz_id: int):
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        flash("Quiz not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))
    try:
        quiz.is_published = not bool(quiz.is_published)
        db.session.commit()
        state = "published" if quiz.is_published else "unpublished"
        flash(f"Quiz '{quiz.title}' {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update quiz visibility.", "error")
    return redirect(url_for("admin.quizzes_list"))


@admin_bp.route("/quizzes/<int:quiz_id>/delete", methods=["POST"])
@admin_required
def delete_quiz(quiz_id: int):
    if request.form.get("confirm_delete") != "yes":
        flash("Quiz deletion requires confirmation.", "warning")
        return redirect(url_for("admin.quizzes_list"))
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        flash("Quiz not found.", "warning")
        return redirect(url_for("admin.quizzes_list"))
    try:
        title = quiz.title
        db.session.delete(quiz)
        db.session.commit()
        flash(f"Deleted quiz '{title}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete quiz.", "error")
    return redirect(url_for("admin.quizzes_list"))


# ==============================================================================
# Cyber Awareness Lab Management (Strictly Safe Fictional Scenarios)
# ==============================================================================

@admin_bp.route("/awareness-lab")
@admin_required
def awareness_lab():
    """Manage safe, fictional phishing-awareness scenarios and student challenge history."""
    activities = AwarenessActivity.query.order_by(AwarenessActivity.id.asc()).all()
    attempts = (
        db.session.query(ChallengeAttempt, Student)
        .join(Student, ChallengeAttempt.student_id == Student.id)
        .order_by(ChallengeAttempt.attempted_at.desc())
        .limit(15)
        .all()
    )
    return render_template(
        "admin/awareness_lab.html",
        active_nav="awareness",
        activities=activities,
        recent_attempts=attempts,
    )


@admin_bp.route("/awareness-lab/create", methods=["POST"])
@admin_required
def create_awareness_activity():
    """Create a safe educational phishing/awareness scenario."""
    title = request.form.get("title", "").strip()
    activity_type = request.form.get("activity_type", "phishing_example").strip()
    channel = request.form.get("channel", "Email").strip()
    sender_label = request.form.get("sender_label", "").strip()
    subject_line = request.form.get("subject_line", "").strip() or title
    message_body = request.form.get("message_body", "").strip()
    expected_verdict = request.form.get("expected_verdict", "suspicious").strip().lower()
    warning_signs_raw = request.form.get("warning_signs", "").strip()
    explanation = request.form.get("explanation", "").strip()
    is_published = bool(request.form.get("is_published"))

    if not all([title, sender_label, message_body, explanation]) or expected_verdict not in ("suspicious", "legitimate"):
        flash("Please complete all required fictional scenario fields.", "error")
        return redirect(url_for("admin.awareness_lab"))

    signs = [line.strip() for line in warning_signs_raw.splitlines() if line.strip()]
    try:
        act = AwarenessActivity(
            title=title,
            activity_type=activity_type,
            channel=channel or "Email",
            sender_label=sender_label,
            subject_line=subject_line,
            message_body=message_body,
            expected_verdict=expected_verdict,
            warning_signs_json=json.dumps(signs),
            explanation=explanation,
            is_published=is_published,
        )
        db.session.add(act)
        db.session.commit()
        flash(f"Added fictional awareness scenario '{act.title}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while saving scenario.", "error")
    return redirect(url_for("admin.awareness_lab"))


@admin_bp.route("/awareness-lab/<int:activity_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_awareness_activity(activity_id: int):
    """Edit learning explanations, warning clues, and publish state of an awareness activity."""
    act = db.session.get(AwarenessActivity, activity_id)
    if act is None:
        flash("Awareness activity not found.", "warning")
        return redirect(url_for("admin.awareness_lab"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        activity_type = request.form.get("activity_type", "phishing_example").strip()
        channel = request.form.get("channel", "Email").strip()
        sender_label = request.form.get("sender_label", "").strip()
        subject_line = request.form.get("subject_line", "").strip() or title
        message_body = request.form.get("message_body", "").strip()
        expected_verdict = request.form.get("expected_verdict", "suspicious").strip().lower()
        warning_signs_raw = request.form.get("warning_signs", "").strip()
        explanation = request.form.get("explanation", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not all([title, sender_label, message_body, explanation]) or expected_verdict not in ("suspicious", "legitimate"):
            flash("All fields are required.", "error")
        else:
            signs = [line.strip() for line in warning_signs_raw.splitlines() if line.strip()]
            try:
                act.title = title
                act.activity_type = activity_type
                act.channel = channel
                act.sender_label = sender_label
                act.subject_line = subject_line
                act.message_body = message_body
                act.expected_verdict = expected_verdict
                act.warning_signs_json = json.dumps(signs)
                act.explanation = explanation
                act.is_published = is_published
                act.updated_at = datetime.now(timezone.utc)
                db.session.commit()
                flash(f"Updated awareness activity '{act.title}'.", "success")
                return redirect(url_for("admin.awareness_lab"))
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while updating awareness scenario.", "error")

    return render_template(
        "admin/awareness_edit.html",
        active_nav="awareness",
        activity=act,
    )


@admin_bp.route("/awareness-lab/<int:activity_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_awareness_publish(activity_id: int):
    act = db.session.get(AwarenessActivity, activity_id)
    if act is None:
        flash("Awareness activity not found.", "warning")
        return redirect(url_for("admin.awareness_lab"))
    try:
        act.is_published = not bool(act.is_published)
        db.session.commit()
        state = "published" if act.is_published else "unpublished"
        flash(f"Scenario '{act.title}' {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update scenario status.", "error")
    return redirect(url_for("admin.awareness_lab"))


@admin_bp.route("/awareness-lab/<int:activity_id>/delete", methods=["POST"])
@admin_required
def delete_awareness_activity(activity_id: int):
    if request.form.get("confirm_delete") != "yes":
        flash("Scenario deletion requires confirmation.", "warning")
        return redirect(url_for("admin.awareness_lab"))
    act = db.session.get(AwarenessActivity, activity_id)
    if act is None:
        flash("Awareness activity not found.", "warning")
        return redirect(url_for("admin.awareness_lab"))
    try:
        title = act.title
        db.session.delete(act)
        db.session.commit()
        flash(f"Deleted awareness scenario '{title}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete awareness scenario.", "error")
    return redirect(url_for("admin.awareness_lab"))


# ==============================================================================
# Student Progress & Analytics Reports
# ==============================================================================

def _build_admin_reports_data(search_q: str = "", perf_filter: str = "all"):
    total_hub_lessons = max(1, Lesson.query.filter_by(is_published=True).count())
    total_domain_lessons = max(1, CyberLesson.query.count())

    query = Student.query
    if search_q:
        pat = f"%{search_q}%"
        query = query.filter(or_(Student.full_name.ilike(pat), Student.email.ilike(pat)))
    students = query.order_by(Student.full_name.asc()).all()

    rows = []
    for st in students:
        hub_done = StudentProgress.query.filter_by(student_id=st.id, completion_status="completed").count()
        hub_pct = round((hub_done / total_hub_lessons) * 100, 1)

        dom_done = CyberLessonProgress.query.filter_by(student_id=st.id, completed=True).count()
        dom_pct = round((dom_done / total_domain_lessons) * 100, 1)

        hub_q = QuizAttempt.query.filter_by(student_id=st.id).all()
        dom_q = CyberQuizAttempt.query.filter_by(student_id=st.id).all()
        all_scores = [a.percentage for a in hub_q] + [a.percentage for a in dom_q]
        avg_quiz = round(sum(all_scores) / len(all_scores), 1) if all_scores else None

        latest_prog = (
            StudentProgress.query.filter_by(student_id=st.id, completion_status="completed")
            .order_by(StudentProgress.completed_at.desc())
            .first()
        )
        latest_lesson_title = latest_prog.lesson.title if latest_prog and latest_prog.lesson else "—"

        if perf_filter == "active" and (hub_done + dom_done + len(all_scores) == 0):
            continue
        if perf_filter == "high" and (avg_quiz is None or avg_quiz < 80.0):
            continue
        if perf_filter == "needs_support" and not (avg_quiz is not None and avg_quiz < 70.0):
            continue

        rows.append(
            {
                "student": st,
                "hub_done": hub_done,
                "hub_pct": hub_pct,
                "dom_done": dom_done,
                "dom_pct": dom_pct,
                "quiz_count": len(all_scores),
                "avg_quiz": avg_quiz,
                "latest_lesson": latest_lesson_title,
            }
        )

    recent_completions = (
        db.session.query(StudentProgress, Student, Lesson)
        .join(Student, StudentProgress.student_id == Student.id)
        .join(Lesson, StudentProgress.lesson_id == Lesson.id)
        .filter(StudentProgress.completion_status == "completed")
        .order_by(StudentProgress.completed_at.desc())
        .limit(15)
        .all()
    )

    return rows, recent_completions, Lesson.query.filter_by(is_published=True).count(), CyberLesson.query.count()


@admin_bp.route("/reports")
@admin_required
def reports():
    """Student-wise completion percentage, quiz performance, and recent activity report."""
    q = request.args.get("q", "").strip()
    perf_filter = request.args.get("filter", "all").strip().lower()
    rows, recent_completions, hub_total, domain_total = _build_admin_reports_data(q, perf_filter)

    return render_template(
        "admin/reports.html",
        active_nav="reports",
        report_rows=rows,
        recent_completions=recent_completions,
        hub_total=hub_total,
        domain_total=domain_total,
        search_q=q,
        perf_filter=perf_filter,
    )


@admin_bp.route("/reports/export")
@admin_required
def export_reports_csv():
    """Export student-wise progress report cleanly as CSV."""
    q = request.args.get("q", "").strip()
    perf_filter = request.args.get("filter", "all").strip().lower()
    rows, _, hub_total, domain_total = _build_admin_reports_data(q, perf_filter)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Student Name",
            "Email",
            "Account Status",
            f"Hub Lessons Completed (/{hub_total})",
            "Hub Completion %",
            f"Domain Lessons Completed (/{domain_total})",
            "Domain Completion %",
            "Quiz Attempts",
            "Average Quiz %",
            "Latest Completed Lesson",
        ]
    )
    for r in rows:
        st = r["student"]
        writer.writerow(
            [
                st.full_name,
                st.email,
                "Active" if st.is_active else "Inactive",
                r["hub_done"],
                r["hub_pct"],
                r["dom_done"],
                r["dom_pct"],
                r["quiz_count"],
                r["avg_quiz"] if r["avg_quiz"] is not None else "N/A",
                r["latest_lesson"],
            ]
        )

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cyberlearn_student_report.csv"},
    )


# ==============================================================================
# Admin Settings (Profile, Password Rotation, Website Info, Session)
# ==============================================================================

@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    """Manage admin profile, password security, website metadata, and active session."""
    site_rec = PlatformSetting.query.first()
    if site_rec is None:
        site_rec = PlatformSetting()
        db.session.add(site_rec)
        db.session.commit()

    if request.method == "POST":
        action = request.form.get("action", "").strip()

        if action == "profile":
            full_name = request.form.get("full_name", "").strip()
            if len(full_name) < 2 or len(full_name) > 100:
                flash("Admin name must be between 2 and 100 characters.", "error")
            else:
                try:
                    current_user.full_name = full_name
                    current_user.updated_at = datetime.now(timezone.utc)
                    db.session.commit()
                    flash("Administrator profile updated.", "success")
                except SQLAlchemyError:
                    db.session.rollback()
                    flash("Unable to update admin profile.", "error")

        elif action == "password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not current_user.check_password(current_pw):
                flash("Current administrator password is incorrect.", "error")
            elif len(new_pw) < 10 or not any(c.isalpha() for c in new_pw) or not any(c.isdigit() for c in new_pw):
                flash("New admin password must be at least 10 characters with letters and numbers.", "error")
            elif new_pw != confirm_pw:
                flash("New password and confirmation do not match.", "error")
            else:
                try:
                    current_user.set_password(new_pw)
                    current_user.updated_at = datetime.now(timezone.utc)
                    db.session.commit()
                    flash("Administrator password changed securely.", "success")
                except SQLAlchemyError:
                    db.session.rollback()
                    flash("Database error while rotating password.", "error")

        elif action == "website":
            site_name = request.form.get("site_name", "").strip() or "CYBERLEARN"
            tagline = request.form.get("tagline", "").strip() or "Learn Smart. Stay Safe. Be Cyber Aware."
            support_email = request.form.get("support_email", "").strip() or "support@cyberlearn.example"
            banner = request.form.get("announcement_banner", "").strip()
            try:
                site_rec.site_name = site_name[:100]
                site_rec.tagline = tagline[:200]
                site_rec.support_email = support_email[:254]
                site_rec.announcement_banner = banner[:300]
                site_rec.updated_at = datetime.now(timezone.utc)
                db.session.commit()
                flash("Website settings saved to PostgreSQL.", "success")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Unable to save website settings.", "error")

    return render_template(
        "admin/settings.html",
        active_nav="settings",
        admin=current_user,
        site_rec=site_rec,
    )


# ==============================================================================
# Study Material Management
# ==============================================================================

@admin_bp.route("/materials")
@admin_required
def materials_list():
    """Manage downloadable/readable cybersecurity study materials."""
    q = request.args.get("q", "").strip()
    course_filter = request.args.get("course_id", "").strip()

    query = StudyMaterial.query
    if course_filter.isdigit():
        query = query.filter_by(course_id=int(course_filter))
    if q:
        pat = f"%{q}%"
        query = query.filter(or_(StudyMaterial.title.ilike(pat), StudyMaterial.description.ilike(pat)))

    materials = query.order_by(StudyMaterial.id.asc()).all()
    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    lessons = Lesson.query.order_by(Lesson.id.asc()).all()
    return render_template(
        "admin/materials.html",
        active_nav="materials",
        materials=materials,
        courses=courses,
        lessons=lessons,
        material_types=MATERIAL_TYPES,
        selected_course_id=course_filter,
        search_q=q,
    )


@admin_bp.route("/materials/create", methods=["POST"])
@admin_required
def create_material():
    """Create a new study material with optional file upload or guide content."""
    title = request.form.get("title", "").strip()
    material_type = request.form.get("material_type", "Study Guide").strip()
    description = request.form.get("description", "").strip()
    content_text = request.form.get("content_text", "").strip()
    resource_url = request.form.get("resource_url", "").strip()
    course_id_raw = request.form.get("course_id", "").strip()
    lesson_id_raw = request.form.get("lesson_id", "").strip()
    is_published = bool(request.form.get("is_published"))

    if not title or not description:
        flash("Material title and description are required.", "error")
        return redirect(url_for("admin.materials_list"))

    try:
        uploaded_path = _save_uploaded_asset(
            request.files.get("material_file"),
            "materials",
            ALLOWED_MATERIAL_EXTS,
            "Study Material",
        )
        if uploaded_path:
            resource_url = uploaded_path

        mat = StudyMaterial(
            title=title,
            material_type=material_type or "Study Guide",
            description=description,
            content_text=content_text,
            resource_url=resource_url,
            course_id=int(course_id_raw) if course_id_raw.isdigit() else None,
            lesson_id=int(lesson_id_raw) if lesson_id_raw.isdigit() else None,
            is_published=is_published,
        )
        db.session.add(mat)
        db.session.commit()
        flash(f"Study material '{mat.title}' created.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    except IntegrityError:
        db.session.rollback()
        flash("A study material with that title already exists.", "error")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while creating study material.", "error")

    return redirect(url_for("admin.materials_list"))


@admin_bp.route("/materials/<int:material_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_material(material_id: int):
    """Edit an existing study material and its course/lesson assignment."""
    mat = db.session.get(StudyMaterial, material_id)
    if mat is None:
        flash("Study material not found.", "warning")
        return redirect(url_for("admin.materials_list"))

    courses = Course.query.order_by(Course.sort_order.asc(), Course.id.asc()).all()
    lessons = Lesson.query.order_by(Lesson.id.asc()).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        material_type = request.form.get("material_type", "Study Guide").strip()
        description = request.form.get("description", "").strip()
        content_text = request.form.get("content_text", "").strip()
        resource_url = request.form.get("resource_url", "").strip()
        course_id_raw = request.form.get("course_id", "").strip()
        lesson_id_raw = request.form.get("lesson_id", "").strip()
        is_published = bool(request.form.get("is_published"))

        if not title or not description:
            flash("Title and description are required.", "error")
        else:
            try:
                uploaded_path = _save_uploaded_asset(
                    request.files.get("material_file"),
                    "materials",
                    ALLOWED_MATERIAL_EXTS,
                    "Study Material",
                )
                if uploaded_path:
                    mat.resource_url = uploaded_path
                elif resource_url != mat.resource_url:
                    mat.resource_url = resource_url

                mat.title = title
                mat.material_type = material_type or "Study Guide"
                mat.description = description
                mat.content_text = content_text
                mat.course_id = int(course_id_raw) if course_id_raw.isdigit() else None
                mat.lesson_id = int(lesson_id_raw) if lesson_id_raw.isdigit() else None
                mat.is_published = is_published
                mat.updated_at = datetime.now(timezone.utc)
                db.session.commit()
                flash(f"Updated study material '{mat.title}'.", "success")
                return redirect(url_for("admin.materials_list"))
            except ValueError as exc:
                flash(str(exc), "error")
            except IntegrityError:
                db.session.rollback()
                flash("Another study material already uses that title.", "error")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while updating study material.", "error")

    return render_template(
        "admin/material_edit.html",
        active_nav="materials",
        material=mat,
        courses=courses,
        lessons=lessons,
        material_types=MATERIAL_TYPES,
    )


@admin_bp.route("/materials/<int:material_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_material_publish(material_id: int):
    mat = db.session.get(StudyMaterial, material_id)
    if mat is None:
        flash("Study material not found.", "warning")
        return redirect(url_for("admin.materials_list"))
    try:
        mat.is_published = not bool(mat.is_published)
        db.session.commit()
        state = "published" if mat.is_published else "unpublished"
        flash(f"Study material '{mat.title}' {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to update study material visibility.", "error")
    return redirect(url_for("admin.materials_list"))


@admin_bp.route("/materials/<int:material_id>/delete", methods=["POST"])
@admin_required
def delete_material(material_id: int):
    if request.form.get("confirm_delete") != "yes":
        flash("Material deletion requires confirmation.", "warning")
        return redirect(url_for("admin.materials_list"))
    mat = db.session.get(StudyMaterial, material_id)
    if mat is None:
        flash("Study material not found.", "warning")
        return redirect(url_for("admin.materials_list"))
    try:
        title = mat.title
        db.session.delete(mat)
        db.session.commit()
        flash(f"Deleted study material '{title}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete study material.", "error")
    return redirect(url_for("admin.materials_list"))
