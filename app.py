"""
CyberLearn - Main Flask Application
-----------------------------------
Full-stack backend powered by Flask, Flask-Login, Flask-WTF (CSRF),
Flask-Migrate, SQLAlchemy, and Neon PostgreSQL.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import wraps
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFError, CSRFProtect, generate_csrf
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from models import (
    Admin,
    AwarenessActivity,
    BeginnerStudyMaterial,
    ChallengeAttempt,
    Course,
    CyberLessonProgress,
    CyberQuizAttempt,
    CyberUserXP,
    Lesson,
    PasswordResetToken,
    PlatformSetting,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    Student,
    StudentProgress,
    StudyMaterial,
    db,
)
from seed_db import PHISHING_CHALLENGE_CASES

# Load project-root .env explicitly before initializing Flask or SQLAlchemy
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.is_file():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

app = Flask(
    __name__,
    static_folder=str(BASE_DIR / "public" / "static"),
    static_url_path="/static",
    template_folder=str(BASE_DIR / "templates"),
)
if os.getenv("VERCEL"):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Secret key must be provided via environment variable (SECRET_KEY or FLASK_SECRET_KEY)
raw_secret_key = (os.getenv("SECRET_KEY") or os.getenv("FLASK_SECRET_KEY") or "").strip()
is_placeholder_secret = not raw_secret_key or "replace-with" in raw_secret_key
app.config["SECRET_KEY_CONFIGURED"] = not is_placeholder_secret
app.config["SECRET_KEY"] = os.urandom(24) if is_placeholder_secret else raw_secret_key

# Harden session cookies (Secure enabled automatically on Vercel HTTPS)
is_production = bool(os.getenv("VERCEL")) or os.getenv("FLASK_ENV") == "production"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = is_production
app.config["REMEMBER_COOKIE_HTTPONLY"] = True
app.config["REMEMBER_COOKIE_SAMESITE"] = "Lax"
app.config["REMEMBER_COOKIE_SECURE"] = is_production
app.config["TEMPLATES_AUTO_RELOAD"] = not bool(os.getenv("VERCEL"))
app.config["WTF_CSRF_TIME_LIMIT"] = 3600

def normalize_database_url(raw_url: str) -> str:
    """Clean common copy-paste artifacts from Neon connection strings."""
    cleaned = (raw_url or "").strip()
    if cleaned.lower().startswith("psql "):
        cleaned = cleaned[5:].strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    if cleaned.startswith("postgres://"):
        cleaned = cleaned.replace("postgres://", "postgresql://", 1)
    return cleaned


# Configure PostgreSQL connection from DATABASE_URL
raw_database_url = normalize_database_url(os.getenv("DATABASE_URL", ""))

is_placeholder_url = any(
    marker in raw_database_url
    for marker in (
        "your-neon-host.neon.tech",
        "username:password@",
        "your-neon-postgresql-connection-string",
    )
)
database_configured = bool(raw_database_url) and not is_placeholder_url

connect_args: dict = {}
if database_configured and not raw_database_url.startswith("sqlite"):
    connect_args["connect_timeout"] = 10
    if ".neon.tech" in raw_database_url and "sslmode=" not in raw_database_url:
        connect_args["sslmode"] = "require"

engine_options: dict = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}
if connect_args:
    engine_options["connect_args"] = connect_args

app.config["DATABASE_CONFIGURED"] = database_configured
app.config["SQLALCHEMY_DATABASE_URI"] = (
    raw_database_url if database_configured else "postgresql://localhost/cyberlearn_unconfigured"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = engine_options

# Initialize Flask extensions
db.init_app(app)
migrate = Migrate(app, db)
csrf = CSRFProtect(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access CyberLearn student features."
login_manager.login_message_category = "warning"
login_manager.session_protection = "strong"

from cyber_domain.routes import cyber_bp  # noqa: E402
from admin_routes import admin_bp  # noqa: E402

app.register_blueprint(cyber_bp)
app.register_blueprint(admin_bp)

# Validation rules and UI metadata
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

YEAR_OF_STUDY_OPTIONS = [
    "1st Year",
    "2nd Year",
    "3rd Year",
    "4th Year",
    "Postgraduate",
]

# Homepage roadmap cards (preserved for the landing page)
LEARNING_TRACKS = [
    {
        "id": "phishing",
        "badge": "Module 01",
        "title": "Phishing & Social Engineering",
        "level": "Beginner",
        "duration": "15 min",
        "description": (
            "Inspect fictional emails from 'ApexCloud' and learn to spot "
            "spoofed domains, urgency traps, and hidden malicious links."
        ),
        "topics": ["Lookalike Domains", "Urgency Scams", "Email Headers"],
        "fictional_lab": "Fictional Lab: ApexCloud Password Alert",
        "accent": "blue",
    },
    {
        "id": "passwords",
        "badge": "Module 02",
        "title": "Password & Auth Defense",
        "level": "Beginner",
        "duration": "12 min",
        "description": (
            "Discover why weak passwords fail against brute-force tools, "
            "how passphrases work, and why Multi-Factor Authentication matters."
        ),
        "topics": ["Passphrases", "MFA Defense", "Credential Stuffing"],
        "fictional_lab": "Fictional Lab: NovaBank MFA Fatigue Check",
        "accent": "violet",
    },
    {
        "id": "network",
        "badge": "Module 03",
        "title": "Network & Wi-Fi Safety",
        "level": "Beginner",
        "duration": "18 min",
        "description": (
            "Understand HTTPS encryption, public Wi-Fi risks at a fictional "
            "campus cafe, and how firewalls filter suspicious traffic."
        ),
        "topics": ["HTTPS & TLS", "Public Wi-Fi Risks", "Firewalls"],
        "fictional_lab": "Fictional Lab: Campus Cafe Guest Wi-Fi",
        "accent": "blue",
    },
    {
        "id": "webapps",
        "badge": "Module 04",
        "title": "Web Security Basics",
        "level": "Beginner",
        "duration": "20 min",
        "description": (
            "Explore how input validation prevents common web flaws like "
            "XSS and SQL injection inside safe, fictional mini-sandboxes."
        ),
        "topics": ["Input Validation", "XSS Basics", "SQLi Concepts"],
        "fictional_lab": "Fictional Lab: Student Portal Input Audit",
        "accent": "violet",
    },
]

# Sliding-window rate limiter for failed login attempts (5 attempts per 5 minutes)
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300
_failed_login_attempts: dict[str, list[float]] = defaultdict(list)


def _rate_limit_key(email: str) -> str:
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "local").split(",")[0].strip()
    return f"{ip}:{email}"


def is_login_rate_limited(email: str) -> bool:
    """Return True if too many failed logins occurred recently for this IP/email."""
    key = _rate_limit_key(email)
    now = time.monotonic()
    recent = [ts for ts in _failed_login_attempts[key] if now - ts < LOGIN_WINDOW_SECONDS]
    _failed_login_attempts[key] = recent
    return len(recent) >= LOGIN_MAX_ATTEMPTS


def record_failed_login(email: str) -> None:
    """Record a failed login timestamp for rate limiting."""
    _failed_login_attempts[_rate_limit_key(email)].append(time.monotonic())


def clear_failed_logins(email: str) -> None:
    """Clear rate-limit history after a successful login."""
    _failed_login_attempts.pop(_rate_limit_key(email), None)


def is_database_ready() -> bool:
    """Return True when PostgreSQL (or test SQLite URI) is configured."""
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    return bool(app.config.get("DATABASE_CONFIGURED")) or uri.startswith("sqlite:")


@app.context_processor
def inject_platform_settings() -> dict:
    """Expose public platform metadata (site name, tagline, banner) safely to templates."""
    default_settings = {
        "site_name": "CYBERLEARN",
        "tagline": "Learn Smart. Stay Safe. Be Cyber Aware.",
        "support_email": "support@cyberlearn.example",
        "announcement_banner": "",
    }
    if not is_database_ready():
        return {"site_settings": default_settings}
    try:
        rec = PlatformSetting.query.first()
        if rec:
            return {
                "site_settings": {
                    "site_name": rec.site_name,
                    "tagline": rec.tagline,
                    "support_email": rec.support_email,
                    "announcement_banner": rec.announcement_banner,
                }
            }
    except SQLAlchemyError:
        db.session.rollback()
    return {"site_settings": default_settings}


@login_manager.user_loader
def load_user(user_id: str) -> Student | Admin | None:
    """Load either an Admin (`admin:<id>`) or active Student (`<id>`) from PostgreSQL."""
    if not is_database_ready() or not user_id:
        return None

    def _fetch():
        if isinstance(user_id, str) and user_id.startswith("admin:"):
            admin_pk = int(user_id.split(":", 1)[1])
            rec = db.session.get(Admin, admin_pk)
            return rec if rec and rec.is_active else None
        student = db.session.get(Student, int(user_id))
        return student if student and getattr(student, "is_active", True) else None

    try:
        return _fetch()
    except OperationalError:
        db.session.rollback()
        try:
            return _fetch()
        except (ValueError, TypeError, SQLAlchemyError):
            return None
    except (ValueError, TypeError, SQLAlchemyError):
        return None


def student_required(view_func):
    """Ensure protected student views cannot be accessed without a Student account."""

    @wraps(view_func)
    @login_required
    def wrapped(*args, **kwargs):
        if getattr(current_user, "is_admin_account", False) or session.get("auth_role") == "admin":
            flash("Signed in as Administrator. Redirected to the Admin Dashboard.", "warning")
            return redirect(url_for("admin.dashboard"))
        return view_func(*args, **kwargs)

    return wrapped


@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    """Handle missing or expired CSRF tokens safely without exposing internals."""
    flash("Your form session expired or failed CSRF verification. Please try again.", "error")
    return redirect(request.referrer or url_for("home")), 403


def is_safe_redirect_url(target: str) -> bool:
    """Allow redirects only to relative paths on this same site."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


def validate_registration_inputs(
    full_name: str,
    email: str,
    college_name: str,
    department: str,
    year_of_study: str,
    password: str,
    confirm_password: str,
) -> dict[str, str]:
    """Validate student registration inputs on the server."""
    errors: dict[str, str] = {}

    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2 or len(full_name) > 100:
        errors["full_name"] = "Full name must be between 2 and 100 characters."

    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 254 or not EMAIL_REGEX.match(email):
        errors["email"] = "Please enter a valid email address."

    if college_name and (len(college_name) < 2 or len(college_name) > 150):
        errors["college_name"] = "College name must be between 2 and 150 characters."

    if department and (len(department) < 2 or len(department) > 100):
        errors["department"] = "Department must be between 2 and 100 characters."

    if year_of_study and year_of_study not in YEAR_OF_STUDY_OPTIONS:
        errors["year_of_study"] = "Please select a valid year of study."

    if not password:
        errors["password"] = "Password is required."
    elif len(password) < 8:
        errors["password"] = "Password must be at least 8 characters long."
    elif not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        errors["password"] = "Password must include at least one letter and one number."

    if not confirm_password:
        errors["confirm_password"] = "Please confirm your password."
    elif password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."

    return errors


def validate_profile_inputs(
    full_name: str,
    college_name: str,
    department: str,
    year_of_study: str,
) -> dict[str, str]:
    """Validate editable profile fields on the server."""
    errors: dict[str, str] = {}

    if not full_name or len(full_name) < 2 or len(full_name) > 100:
        errors["full_name"] = "Full name must be between 2 and 100 characters."
    if not college_name or len(college_name) < 2 or len(college_name) > 150:
        errors["college_name"] = "College name must be between 2 and 150 characters."
    if not department or len(department) < 2 or len(department) > 100:
        errors["department"] = "Department must be between 2 and 100 characters."
    if year_of_study not in YEAR_OF_STUDY_OPTIONS:
        errors["year_of_study"] = "Please select a valid year of study."

    return errors


def build_student_learning_metrics(student_id: int) -> dict:
    """
    Query PostgreSQL for a student's lessons, quizzes, challenge history,
    topic-wise breakdown, recommendations, and educational learning score.
    """
    all_lessons = Lesson.query.filter_by(is_published=True).order_by(Lesson.id.asc()).all()
    progress_rows = StudentProgress.query.filter_by(
        student_id=student_id,
        completion_status="completed",
    ).all()
    completed_map = {row.lesson_id: row for row in progress_rows}

    quiz_attempts = (
        QuizAttempt.query.filter_by(student_id=student_id)
        .order_by(QuizAttempt.attempted_at.desc())
        .all()
    )
    challenge_attempts = (
        ChallengeAttempt.query.filter_by(student_id=student_id)
        .order_by(ChallengeAttempt.attempted_at.desc())
        .all()
    )

    total_lessons = len(all_lessons)
    lessons_completed = len(completed_map)
    lesson_completion_pct = round((lessons_completed / total_lessons) * 100, 1) if total_lessons else 0.0

    total_quiz_attempts = len(quiz_attempts)
    avg_quiz_score = (
        round(sum(a.percentage for a in quiz_attempts) / total_quiz_attempts, 1)
        if total_quiz_attempts
        else None
    )

    latest_challenge = challenge_attempts[0] if challenge_attempts else None
    best_challenge_pct = (
        max(c.percentage for c in challenge_attempts) if challenge_attempts else 0.0
    )

    attempts_by_topic: dict[str, list[QuizAttempt]] = {}
    for attempt in quiz_attempts:
        attempts_by_topic.setdefault(attempt.topic, []).append(attempt)

    topic_stats = []
    strong_topics = []
    revision_topics = []
    not_started_topics = []

    for lesson in all_lessons:
        lesson_attempts = attempts_by_topic.get(lesson.topic, [])
        is_completed = lesson.id in completed_map
        avg_topic = (
            round(sum(a.percentage for a in lesson_attempts) / len(lesson_attempts), 1)
            if lesson_attempts
            else None
        )

        if avg_topic is not None:
            if avg_topic >= 75.0:
                status = "Strong"
                strong_topics.append(lesson.topic)
            else:
                status = "Needs Revision"
                revision_topics.append(lesson.topic)
        elif is_completed:
            status = "Quiz Pending"
            not_started_topics.append(lesson.topic)
        else:
            status = "Not Started"
            not_started_topics.append(lesson.topic)

        topic_stats.append(
            {
                "lesson": lesson,
                "is_completed": is_completed,
                "attempt_count": len(lesson_attempts),
                "avg_score": avg_topic,
                "status": status,
            }
        )

    recommended_lessons = []
    seen_ids = set()
    for item in topic_stats:
        if item["status"] == "Needs Revision" and item["lesson"].id not in seen_ids:
            recommended_lessons.append(item["lesson"])
            seen_ids.add(item["lesson"].id)
    for item in topic_stats:
        if not item["is_completed"] and item["lesson"].id not in seen_ids:
            recommended_lessons.append(item["lesson"])
            seen_ids.add(item["lesson"].id)
    for item in topic_stats:
        if item["status"] == "Quiz Pending" and item["lesson"].id not in seen_ids:
            recommended_lessons.append(item["lesson"])
            seen_ids.add(item["lesson"].id)

    activity_feed = []
    for row in progress_rows:
        if row.completed_at:
            activity_feed.append(
                {
                    "timestamp": row.completed_at,
                    "kind": "Lesson Completed",
                    "detail": row.lesson.title if row.lesson else f"Lesson #{row.lesson_id}",
                    "badge": "Completed",
                    "accent": "safe",
                }
            )
    for qa in quiz_attempts:
        activity_feed.append(
            {
                "timestamp": qa.attempted_at,
                "kind": "Quiz Attempt",
                "detail": f"{qa.topic} ({qa.score}/{qa.total_questions})",
                "badge": f"{qa.percentage}%",
                "accent": "blue",
            }
        )
    for ca in challenge_attempts:
        activity_feed.append(
            {
                "timestamp": ca.attempted_at,
                "kind": ca.challenge_type,
                "detail": f"Scored {ca.score}/{ca.total_questions} fictional cases",
                "badge": f"{ca.percentage}%",
                "accent": "violet",
            }
        )

    def _sort_key(entry: dict) -> datetime:
        ts = entry["timestamp"]
        return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts

    activity_feed.sort(key=_sort_key, reverse=True)

    # Calculate consecutive active learning days ending today or yesterday
    active_dates = {_sort_key(entry).date() for entry in activity_feed}
    today_utc = datetime.now(timezone.utc).date()
    streak_days = 0
    cursor_date = today_utc if today_utc in active_dates else today_utc - timedelta(days=1)
    while cursor_date in active_dates:
        streak_days += 1
        cursor_date -= timedelta(days=1)

    # Cyber Risk Learning Score (0-100 educational progress indicator only)
    quiz_component = avg_quiz_score if avg_quiz_score is not None else 0.0
    learning_score = round(
        (lesson_completion_pct * 0.40) + (quiz_component * 0.40) + (best_challenge_pct * 0.20)
    )
    if learning_score >= 80:
        learning_tier = "Academy Defender"
    elif learning_score >= 55:
        learning_tier = "Cyber Aware"
    elif learning_score >= 25:
        learning_tier = "Building Momentum"
    else:
        learning_tier = "Getting Started"

    published_courses = (
        Course.query.filter_by(is_published=True)
        .order_by(Course.sort_order.asc(), Course.id.asc())
        .all()
    )
    course_progress = []
    for c in published_courses:
        pub_lessons = [l for l in c.lessons if l.is_published]
        done_in_course = sum(1 for l in pub_lessons if l.id in completed_map)
        pct_course = round((done_in_course / len(pub_lessons)) * 100, 1) if pub_lessons else 0.0
        pub_mats = sum(1 for m in c.study_materials if m.is_published)
        course_progress.append(
            {
                "course": c,
                "lessons": pub_lessons,
                "total_lessons": len(pub_lessons),
                "completed_lessons": done_in_course,
                "completion_pct": pct_course,
                "materials_count": pub_mats,
            }
        )

    cyber_xp_rec = CyberUserXP.query.filter_by(student_id=student_id).first()
    cyber_domain_summary = {
        "lessons_completed": CyberLessonProgress.query.filter_by(student_id=student_id, completed=True).count(),
        "quizzes_taken": CyberQuizAttempt.query.filter_by(student_id=student_id).count(),
        "total_xp": cyber_xp_rec.total_xp if cyber_xp_rec else 0,
    }

    return {
        "total_lessons": total_lessons,
        "lessons_completed": lessons_completed,
        "lesson_completion_pct": lesson_completion_pct,
        "completed_lesson_ids": set(completed_map.keys()),
        "quiz_attempts": quiz_attempts,
        "total_quiz_attempts": total_quiz_attempts,
        "avg_quiz_score": avg_quiz_score,
        "challenge_attempts": challenge_attempts,
        "latest_challenge": latest_challenge,
        "best_challenge_pct": best_challenge_pct,
        "topic_stats": topic_stats,
        "strong_topics": strong_topics,
        "revision_topics": revision_topics,
        "not_started_topics": not_started_topics,
        "recommended_lessons": recommended_lessons[:3],
        "recent_activity": activity_feed[:6],
        "learning_score": learning_score,
        "learning_tier": learning_tier,
        "learning_streak_days": streak_days,
        "active_learning_days": len(active_dates),
        "course_progress": course_progress,
        "cyber_domain_summary": cyber_domain_summary,
    }


# ==============================================================================
# Public Routes (Homepage, About, Tracks, Awareness Lab, Auth)
# ==============================================================================

@app.route("/")
def home():
    """Render the CyberLearn homepage with published PostgreSQL courses and real stats."""
    db_courses = []
    home_stats = {
        "courses_count": len(LEARNING_TRACKS),
        "lessons_count": 8,
        "questions_count": 24,
    }
    course_progress_map: dict[int, dict] = {}

    if is_database_ready():
        try:
            db_courses = (
                Course.query.filter_by(is_published=True)
                .order_by(Course.sort_order.asc(), Course.id.asc())
                .all()
            )
            pub_lessons_count = Lesson.query.filter_by(is_published=True).count()
            total_q_count = QuizQuestion.query.count()
            if db_courses:
                home_stats["courses_count"] = len(db_courses)
            if pub_lessons_count:
                home_stats["lessons_count"] = pub_lessons_count
            if total_q_count:
                home_stats["questions_count"] = total_q_count

            if current_user.is_authenticated and not getattr(current_user, "is_admin_account", False):
                completed_ids = {
                    p.lesson_id
                    for p in StudentProgress.query.filter_by(
                        student_id=current_user.id,
                        completion_status="completed",
                    ).all()
                }
                for c in db_courses:
                    pub_lessons = [l for l in c.lessons if l.is_published]
                    done = sum(1 for l in pub_lessons if l.id in completed_ids)
                    pct = round((done / len(pub_lessons)) * 100) if pub_lessons else 0
                    course_progress_map[c.id] = {
                        "done": done,
                        "total": len(pub_lessons),
                        "pct": pct,
                    }
        except SQLAlchemyError:
            db.session.rollback()

    return render_template(
        "index.html",
        tracks=LEARNING_TRACKS,
        db_courses=db_courses,
        home_stats=home_stats,
        course_progress_map=course_progress_map,
    )


@app.route("/tracks")
def tracks():
    """Navigate cleanly to student courses catalog or homepage tracks section."""
    if current_user.is_authenticated and not getattr(current_user, "is_admin_account", False):
        return redirect(url_for("student_courses"))
    return redirect(url_for("home") + "#tracks")


@app.route("/awareness-lab")
def awareness_lab():
    """Navigate cleanly to the interactive Awareness Lab section."""
    return redirect(url_for("home") + "#daily-brief")


@app.route("/about")
def about():
    """Render the About & How CyberLearn Works page."""
    return render_template("about.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Handle student sign-up directly in Neon PostgreSQL with Werkzeug password hashing."""
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin_account", False):
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("dashboard"))

    errors: dict[str, str] = {}
    form_data = {
        "full_name": "",
        "email": "",
        "college_name": "",
        "department": "",
        "year_of_study": "",
    }

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        college_name = request.form.get("college_name", "").strip()
        department = request.form.get("department", "").strip()
        year_of_study = request.form.get("year_of_study", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {
            "full_name": full_name,
            "email": email,
            "college_name": college_name,
            "department": department,
            "year_of_study": year_of_study,
        }
        errors = validate_registration_inputs(
            full_name,
            email,
            college_name,
            department,
            year_of_study,
            password,
            confirm_password,
        )

        if not errors:
            if not is_database_ready():
                flash(
                    "PostgreSQL database is not configured yet. Add your Neon DATABASE_URL to .env and run python init_db.py.",
                    "error",
                )
            else:
                try:
                    try:
                        existing_student = Student.query.filter(
                            func.lower(Student.email) == email
                        ).first()
                    except OperationalError:
                        db.session.rollback()
                        existing_student = Student.query.filter(
                            func.lower(Student.email) == email
                        ).first()

                    if existing_student:
                        errors["email"] = "An account with this email address already exists."
                    else:
                        new_student = Student(
                            full_name=full_name,
                            email=email,
                            college_name=college_name,
                            department=department,
                            year_of_study=year_of_study,
                        )
                        new_student.set_password(password)
                        db.session.add(new_student)
                        db.session.commit()

                        flash(
                            "Registration successful! Please log in with your email and password.",
                            "success",
                        )
                        return redirect(url_for("login"))
                except IntegrityError:
                    db.session.rollback()
                    errors["email"] = "An account with this email address already exists."
                except SQLAlchemyError:
                    db.session.rollback()
                    flash(
                        "Unable to save registration to PostgreSQL. Verify DATABASE_URL and run python init_db.py.",
                        "error",
                    )

    return render_template(
        "register.html",
        errors=errors,
        form_data=form_data,
        year_options=YEAR_OF_STUDY_OPTIONS,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate a registered student against Neon PostgreSQL using Werkzeug + Flask-Login."""
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin_account", False):
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("dashboard"))

    errors: dict[str, str] = {}
    form_data = {"email": ""}
    next_url = request.args.get("next", "")

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember_me"))
        next_url = request.form.get("next", "")
        form_data = {"email": email}

        if not email:
            errors["email"] = "Email address is required."
        elif not EMAIL_REGEX.match(email):
            errors["email"] = "Please enter a valid email address."

        if not password:
            errors["password"] = "Password is required."

        if not errors:
            if is_login_rate_limited(email):
                flash(
                    "Too many failed login attempts. Please wait a few minutes and try again.",
                    "error",
                )
            elif not is_database_ready():
                flash(
                    "PostgreSQL database is not configured yet. Add your Neon DATABASE_URL to .env and run python init_db.py.",
                    "error",
                )
            else:
                try:
                    try:
                        student = Student.query.filter(
                            func.lower(Student.email) == email
                        ).first()
                    except OperationalError:
                        db.session.rollback()
                        student = Student.query.filter(
                            func.lower(Student.email) == email
                        ).first()

                    if student and student.check_password(password):
                        if not getattr(student, "is_active", True):
                            flash(
                                "Your student account has been deactivated by an administrator. Contact support for assistance.",
                                "error",
                            )
                        else:
                            clear_failed_logins(email)
                            session.clear()
                            g.pop("csrf_token", None)
                            generate_csrf()
                            session["auth_role"] = "student"
                            login_user(student, remember=remember)

                            flash(f"Welcome back, {student.full_name}!", "success")
                            if is_safe_redirect_url(next_url):
                                return redirect(next_url)
                            return redirect(url_for("dashboard"))
                    else:
                        record_failed_login(email)
                        flash("Invalid email or password.", "error")
                except SQLAlchemyError:
                    db.session.rollback()
                    flash(
                        "Could not reach PostgreSQL. Verify DATABASE_URL and ensure tables exist (python init_db.py).",
                        "error",
                    )

    return render_template(
        "login.html",
        errors=errors,
        form_data=form_data,
        next_url=next_url,
    )


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Handle Forgot Password safely using PostgreSQL PasswordResetToken records."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    errors: dict[str, str] = {}
    email_value = ""
    sent = False

    if request.method == "POST":
        email_value = request.form.get("email", "").strip().lower()
        if not email_value:
            errors["email"] = "Email address is required."
        elif len(email_value) > 254 or not EMAIL_REGEX.match(email_value):
            errors["email"] = "Please enter a valid email address."

        if not errors and is_database_ready():
            try:
                student = Student.query.filter(func.lower(Student.email) == email_value).first()
                if student:
                    token_rec, _raw = PasswordResetToken.create_for_student(student.id)
                    db.session.add(token_rec)
                    db.session.commit()
                sent = True
                flash(
                    "If an account exists for that email address, password reset instructions have been prepared. Automated email delivery is not configured yet—contact your administrator if you need assistance resetting access.",
                    "success",
                )
            except SQLAlchemyError:
                db.session.rollback()
                flash("Unable to process password reset request right now.", "error")
        elif not errors:
            flash("PostgreSQL database is not configured yet.", "error")

    return render_template("forgot_password.html", errors=errors, email_value=email_value, sent=sent)


@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    """Validate single-use SHA-256 PasswordResetToken and update password in PostgreSQL."""
    errors: dict[str, str] = {}
    raw_token = (request.args.get("token") or request.form.get("token") or "").strip()

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not password:
            errors["password"] = "New password is required."
        elif len(password) < 8:
            errors["password"] = "Password must be at least 8 characters long."
        elif not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
            errors["password"] = "Password must include at least one letter and one number."

        if not confirm_password:
            errors["confirm_password"] = "Please confirm your new password."
        elif password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            token_rec = (
                PasswordResetToken.query.filter_by(
                    token_hash=PasswordResetToken.hash_raw_token(raw_token)
                ).first()
                if raw_token
                else None
            )
            if not token_rec or not token_rec.is_valid():
                flash("Password reset token is missing, invalid, or expired.", "error")
                return redirect(url_for("forgot_password"))

            try:
                student = db.session.get(Student, token_rec.student_id)
                if student is None:
                    flash("Student account not found.", "error")
                    return redirect(url_for("forgot_password"))
                student.set_password(password)
                student.updated_at = datetime.now(timezone.utc)
                token_rec.used_at = datetime.now(timezone.utc)
                db.session.commit()
                flash("Your password has been updated! Please sign in with your new password.", "success")
                return redirect(url_for("login"))
            except SQLAlchemyError:
                db.session.rollback()
                flash("Database error while updating password.", "error")

    return render_template(
        "reset_password.html",
        errors=errors,
        has_server_token=bool(raw_token),
        raw_token=raw_token,
    )


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """End the current user's Flask-Login session safely."""
    was_admin = getattr(current_user, "is_admin_account", False) or session.get("auth_role") == "admin"
    logout_user()
    session.clear()
    g.pop("csrf_token", None)
    flash("You have been logged out securely.", "success")
    return redirect(url_for("admin.login") if was_admin else url_for("login"))


# ==============================================================================
# Protected Student Routes (Dashboard, Profile, Lessons, Challenge, Quiz, Report)
# ==============================================================================

@app.route("/dashboard")
@student_required
def dashboard():
    """Personalized student dashboard backed by real PostgreSQL queries."""
    try:
        metrics = build_student_learning_metrics(current_user.id)
    except SQLAlchemyError:
        flash(
            "Unable to load dashboard metrics from PostgreSQL. Ensure `init_db.py` and `seed_db.py` have been run.",
            "error",
        )
        metrics = {
            "total_lessons": 0,
            "lessons_completed": 0,
            "lesson_completion_pct": 0.0,
            "total_quiz_attempts": 0,
            "avg_quiz_score": None,
            "recent_activity": [],
            "recommended_lessons": [],
            "learning_score": 0,
            "learning_tier": "Getting Started",
            "learning_streak_days": 0,
            "active_learning_days": 0,
        }
    return render_template("dashboard.html", student=current_user, metrics=metrics)


@app.route("/profile")
@student_required
def profile():
    """Display the logged-in student's profile directly from Neon PostgreSQL."""
    return render_template(
        "profile.html",
        student=current_user,
        year_options=YEAR_OF_STUDY_OPTIONS,
        errors={},
    )


@app.route("/profile/update", methods=["POST"])
@student_required
def update_profile():
    """Validate and save edits directly to the logged-in student's PostgreSQL record."""
    full_name = request.form.get("full_name", "").strip()
    college_name = request.form.get("college_name", "").strip()
    department = request.form.get("department", "").strip()
    year_of_study = request.form.get("year_of_study", "").strip()

    errors = validate_profile_inputs(full_name, college_name, department, year_of_study)
    if errors:
        for msg in errors.values():
            flash(msg, "error")
        return render_template(
            "profile.html",
            student=current_user,
            year_options=YEAR_OF_STUDY_OPTIONS,
            errors=errors,
        ), 400

    try:
        current_user.full_name = full_name
        current_user.college_name = college_name
        current_user.department = department
        current_user.year_of_study = year_of_study
        current_user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        flash("Your profile has been updated in PostgreSQL.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while updating your profile.", "error")

    return redirect(url_for("profile"))


@app.route("/courses")
@student_required
def student_courses():
    """Display published cybersecurity courses with lessons, progress, and study materials."""
    selected_category = request.args.get("category", "").strip()
    try:
        all_courses = (
            Course.query.filter_by(is_published=True)
            .order_by(Course.sort_order.asc(), Course.id.asc())
            .all()
        )
        categories = sorted({c.category for c in all_courses})
        courses_filtered = (
            [c for c in all_courses if c.category == selected_category]
            if selected_category
            else all_courses
        )
        completed_ids = {
            p.lesson_id
            for p in StudentProgress.query.filter_by(
                student_id=current_user.id,
                completion_status="completed",
            ).all()
        }
        course_cards = []
        for c in courses_filtered:
            pub_lessons = [l for l in c.lessons if l.is_published]
            done = sum(1 for l in pub_lessons if l.id in completed_ids)
            pct = round((done / len(pub_lessons)) * 100, 1) if pub_lessons else 0.0
            pub_materials = [m for m in c.study_materials if m.is_published]
            course_cards.append(
                {
                    "course": c,
                    "lessons": pub_lessons,
                    "completed_lessons": done,
                    "total_lessons": len(pub_lessons),
                    "completion_pct": pct,
                    "materials": pub_materials,
                }
            )
    except SQLAlchemyError:
        flash("Unable to load courses from PostgreSQL.", "error")
        categories = []
        course_cards = []
        completed_ids = set()

    return render_template(
        "courses.html",
        course_cards=course_cards,
        categories=categories,
        selected_category=selected_category,
        completed_ids=completed_ids,
    )


@app.route("/study-materials")
@student_required
def study_materials():
    """Student Study Materials library connected to PostgreSQL `study_materials` and `beginner_study_materials`."""
    course_filter = request.args.get("course_id", "").strip()
    module_filter = request.args.get("module", "").strip()
    q = request.args.get("q", "").strip()
    try:
        query = StudyMaterial.query.filter_by(is_published=True)
        if course_filter.isdigit():
            query = query.filter_by(course_id=int(course_filter))
        if q:
            pat = f"%{q}%"
            query = query.filter(
                or_(
                    StudyMaterial.title.ilike(pat),
                    StudyMaterial.description.ilike(pat),
                    StudyMaterial.material_type.ilike(pat),
                )
            )
        materials_list = query.order_by(StudyMaterial.id.asc()).all()
        courses_list = (
            Course.query.filter_by(is_published=True)
            .order_by(Course.sort_order.asc(), Course.id.asc())
            .all()
        )

        # Beginner Study Materials organized by module
        b_query = BeginnerStudyMaterial.query.filter_by(is_published=True)
        if module_filter.isdigit():
            b_query = b_query.filter_by(module_number=int(module_filter))
        if q:
            pat = f"%{q}%"
            b_query = b_query.filter(
                or_(
                    BeginnerStudyMaterial.title.ilike(pat),
                    BeginnerStudyMaterial.summary.ilike(pat),
                    BeginnerStudyMaterial.module_title.ilike(pat),
                    BeginnerStudyMaterial.content_body.ilike(pat),
                )
            )
        beginner_items = b_query.order_by(
            BeginnerStudyMaterial.module_number.asc(),
            BeginnerStudyMaterial.topic_order.asc(),
            BeginnerStudyMaterial.id.asc(),
        ).all()

        all_modules_rows = (
            db.session.query(
                BeginnerStudyMaterial.module_number,
                BeginnerStudyMaterial.module_title,
            )
            .filter_by(is_published=True)
            .distinct()
            .order_by(BeginnerStudyMaterial.module_number.asc())
            .all()
        )
        beginner_module_tabs = [
            {"module_number": num, "module_title": title}
            for num, title in all_modules_rows
        ]
    except SQLAlchemyError:
        flash("Unable to load study materials from PostgreSQL.", "error")
        materials_list = []
        courses_list = []
        beginner_items = []
        beginner_module_tabs = []

    grouped_map = {}
    for item in beginner_items:
        bucket = grouped_map.setdefault(
            item.module_number,
            {
                "module_number": item.module_number,
                "module_title": item.module_title,
                "topics": [],
            },
        )
        bucket["topics"].append(item)
    beginner_modules = [grouped_map[k] for k in sorted(grouped_map.keys())]

    return render_template(
        "study_materials.html",
        materials=materials_list,
        courses=courses_list,
        beginner_modules=beginner_modules,
        beginner_module_tabs=beginner_module_tabs,
        beginner_total=len(beginner_items),
        selected_course_id=course_filter,
        selected_module=module_filter,
        search_q=q,
    )


@app.route("/study-materials/beginner/<string:slug>")
@student_required
def beginner_study_material_detail(slug: str):
    """Render a dedicated beginner study material guide with Prev/Next navigation."""
    try:
        material = BeginnerStudyMaterial.query.filter_by(
            slug=slug, is_published=True
        ).first()
        if material is None:
            flash("Beginner study material not found.", "warning")
            return redirect(url_for("study_materials"))

        ordered_items = (
            BeginnerStudyMaterial.query.filter_by(is_published=True)
            .order_by(
                BeginnerStudyMaterial.module_number.asc(),
                BeginnerStudyMaterial.topic_order.asc(),
                BeginnerStudyMaterial.id.asc(),
            )
            .all()
        )
    except SQLAlchemyError:
        flash("Unable to load beginner study material.", "error")
        return redirect(url_for("study_materials"))

    idx = next((i for i, item in enumerate(ordered_items) if item.id == material.id), -1)
    prev_item = ordered_items[idx - 1] if idx > 0 else None
    next_item = ordered_items[idx + 1] if 0 <= idx < len(ordered_items) - 1 else None
    same_module_items = [
        item for item in ordered_items if item.module_number == material.module_number
    ]

    return render_template(
        "beginner_study_material_detail.html",
        material=material,
        key_concepts=material.get_key_concepts(),
        same_module_items=same_module_items,
        prev_item=prev_item,
        next_item=next_item,
    )


@app.route("/study-materials/beginner/<int:material_id>/download")
@student_required
def download_beginner_study_material(material_id: int):
    """Download a beginner study material guide as a formatted .txt reference sheet."""
    mat = db.session.get(BeginnerStudyMaterial, material_id)
    if mat is None or not mat.is_published:
        flash("Beginner study material not found.", "warning")
        return redirect(url_for("study_materials"))

    safe_name = re.sub(r"[^a-z0-9_-]+", "_", mat.title.lower()).strip("_") or f"beginner_material_{mat.id}"
    concepts_txt = "\n".join(f"  * {c}" for c in mat.get_key_concepts())
    body = (
        f"CYBERLEARN BEGINNER STUDY MATERIAL\n"
        f"Module {mat.module_number}: {mat.module_title}\n"
        f"Topic {mat.topic_order}: {mat.title}\n"
        f"Level: {mat.difficulty} | Est. Reading Time: {mat.estimated_minutes} min\n"
        f"{'=' * 60}\n\n"
        f"SUMMARY\n{mat.summary}\n\n"
        f"EXPLANATION\n{mat.content_body}\n\n"
        f"KEY CONCEPTS\n{concepts_txt}\n\n"
        f"REAL-WORLD EXAMPLE\n{mat.real_world_example}\n\n"
        f"SAFETY TIP\n{mat.safety_tip}\n"
    )
    return Response(
        body,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.txt"'},
    )


@app.route("/study-materials/<int:material_id>/download")
@student_required
def download_study_material(material_id: int):
    """Download a published study material text guide safely or redirect to its uploaded resource."""
    mat = db.session.get(StudyMaterial, material_id)
    if mat is None or not mat.is_published:
        flash("Study material not found.", "warning")
        return redirect(url_for("study_materials"))

    if mat.resource_url and mat.resource_url.startswith("/static/"):
        return redirect(mat.resource_url)

    safe_name = re.sub(r"[^a-z0-9_-]+", "_", mat.title.lower()).strip("_") or f"material_{mat.id}"
    body = f"{mat.title}\nType: {mat.material_type}\n{'=' * 50}\n\n{mat.description}\n\n{mat.content_text}\n"
    return Response(
        body,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.txt"'},
    )


@app.route("/lessons")
@student_required
def lessons():
    """Cyber Safety Learning Hub listing published PostgreSQL lessons and progress."""
    selected_topic = request.args.get("topic", "").strip()
    selected_course_id = request.args.get("course_id", "").strip()
    search_query = request.args.get("q", "").strip()
    try:
        all_lessons = Lesson.query.filter_by(is_published=True).order_by(Lesson.id.asc()).all()
        all_courses = (
            Course.query.filter_by(is_published=True)
            .order_by(Course.sort_order.asc(), Course.id.asc())
            .all()
        )
        topics = sorted({lesson.topic for lesson in all_lessons})
        filtered_lessons = list(all_lessons)
        if selected_course_id.isdigit():
            cid = int(selected_course_id)
            filtered_lessons = [l for l in filtered_lessons if l.course_id == cid]
        if selected_topic:
            filtered_lessons = [l for l in filtered_lessons if l.topic == selected_topic]
        if search_query:
            q_lower = search_query.lower()
            filtered_lessons = [
                l
                for l in filtered_lessons
                if q_lower in l.title.lower()
                or q_lower in l.topic.lower()
                or q_lower in l.description.lower()
            ]
        completed_ids = {
            p.lesson_id
            for p in StudentProgress.query.filter_by(
                student_id=current_user.id,
                completion_status="completed",
            ).all()
        }
    except SQLAlchemyError:
        flash("Unable to load lessons from PostgreSQL. Run `python init_db.py` and `python seed_db.py`.", "error")
        all_lessons = []
        all_courses = []
        topics = []
        filtered_lessons = []
        completed_ids = set()

    return render_template(
        "lessons.html",
        lessons=filtered_lessons,
        courses=all_courses,
        topics=topics,
        selected_topic=selected_topic,
        selected_course_id=selected_course_id,
        search_query=search_query,
        completed_ids=completed_ids,
        total_count=len(all_lessons),
        completed_count=len(completed_ids),
    )


@app.route("/lessons/<int:lesson_id>")
@app.route("/lesson/<int:lesson_id>")
@student_required
def lesson_detail(lesson_id: int):
    """Display a published PostgreSQL lesson with Previous/Next navigation, materials & completion."""
    try:
        all_lessons = Lesson.query.filter_by(is_published=True).order_by(Lesson.id.asc()).all()
        lesson = next((l for l in all_lessons if l.id == lesson_id), None)
    except SQLAlchemyError:
        flash("Database error while loading this lesson.", "error")
        return redirect(url_for("lessons"))

    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("lessons"))

    idx = all_lessons.index(lesson)
    prev_lesson = all_lessons[idx - 1] if idx > 0 else None
    next_lesson = all_lessons[idx + 1] if idx + 1 < len(all_lessons) else None

    progress = StudentProgress.query.filter_by(
        student_id=current_user.id,
        lesson_id=lesson.id,
    ).first()
    is_completed = bool(progress and progress.completion_status == "completed")
    completed_lesson_ids = {
        p.lesson_id
        for p in StudentProgress.query.filter_by(
            student_id=current_user.id,
            completion_status="completed",
        ).all()
    }
    related_materials = (
        StudyMaterial.query.filter(
            StudyMaterial.is_published.is_(True),
            or_(
                StudyMaterial.lesson_id == lesson.id,
                (StudyMaterial.course_id == lesson.course_id) if lesson.course_id else (StudyMaterial.lesson_id == lesson.id),
            ),
        )
        .order_by(StudyMaterial.id.asc())
        .all()
    )

    return render_template(
        "lesson_detail.html",
        lesson=lesson,
        all_lessons=all_lessons,
        lesson_number=idx + 1,
        total_lessons=len(all_lessons),
        completed_lesson_ids=completed_lesson_ids,
        sections=lesson.get_sections(),
        is_completed=is_completed,
        progress=progress,
        question_count=len(lesson.questions),
        related_materials=related_materials,
        prev_lesson=prev_lesson,
        next_lesson=next_lesson,
    )


@app.route("/lessons/<int:lesson_id>/complete", methods=["POST"])
@app.route("/lesson/<int:lesson_id>/complete", methods=["POST"])
@student_required
def complete_lesson(lesson_id: int):
    """Save lesson completion in PostgreSQL without creating duplicate progress rows."""
    try:
        lesson = db.session.get(Lesson, lesson_id)
        if lesson is None or not lesson.is_published:
            flash("Lesson not found.", "warning")
            return redirect(url_for("lessons"))

        progress = StudentProgress.query.filter_by(
            student_id=current_user.id,
            lesson_id=lesson.id,
        ).first()

        if progress is None:
            progress = StudentProgress(
                student_id=current_user.id,
                lesson_id=lesson.id,
                completion_status="completed",
                completed_at=datetime.now(timezone.utc),
            )
            db.session.add(progress)
            db.session.commit()
            flash(f"Marked '{lesson.title}' as completed!", "success")
        elif progress.completion_status != "completed":
            progress.completion_status = "completed"
            progress.completed_at = datetime.now(timezone.utc)
            db.session.commit()
            flash(f"Marked '{lesson.title}' as completed!", "success")
        else:
            flash(f"'{lesson.title}' is already marked as completed.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not save lesson completion to PostgreSQL.", "error")

    return redirect(url_for("lesson_detail", lesson_id=lesson_id))


@app.route("/phishing-challenge", methods=["GET", "POST"])
@app.route("/challenge/submit", methods=["POST"])
@student_required
def phishing_challenge():
    """Phishing Detective Challenge graded on the server using safe fictional messages."""
    try:
        db_activities = (
            AwarenessActivity.query.filter_by(is_published=True)
            .order_by(AwarenessActivity.id.asc())
            .all()
        )
        cases = [a.to_challenge_dict() for a in db_activities] if db_activities else list(PHISHING_CHALLENGE_CASES)
    except SQLAlchemyError:
        cases = list(PHISHING_CHALLENGE_CASES)

    submitted_answers: dict[int, str] = {}
    results = None
    score = None

    if request.method == "POST":
        missing = False
        for case in cases:
            choice = request.form.get(f"case_{case['id']}", "").strip().lower()
            if choice not in ("suspicious", "legitimate"):
                missing = True
            else:
                submitted_answers[case["id"]] = choice

        if missing or not cases:
            flash(f"Please classify all {len(cases)} fictional messages as Suspicious or Legitimate before submitting.", "warning")
        else:
            correct_count = 0
            results = []
            for case in cases:
                user_choice = submitted_answers[case["id"]]
                expected_choice = "suspicious" if case["is_suspicious"] else "legitimate"
                is_correct = user_choice == expected_choice
                if is_correct:
                    correct_count += 1
                results.append(
                    {
                        "case": case,
                        "user_choice": user_choice,
                        "expected_choice": expected_choice,
                        "is_correct": is_correct,
                    }
                )

            score = correct_count
            total_questions = len(cases)
            try:
                attempt = ChallengeAttempt(
                    student_id=current_user.id,
                    challenge_type="Phishing Detective",
                    score=score,
                    total_questions=total_questions,
                )
                db.session.add(attempt)
                db.session.commit()
                flash(
                    f"Challenge submitted! You scored {score} out of {total_questions}.",
                    "success" if score >= max(1, total_questions - 1) else "warning",
                )
            except SQLAlchemyError:
                db.session.rollback()
                flash("Graded your answers, but could not save your score to PostgreSQL.", "error")

    try:
        past_attempts = (
            ChallengeAttempt.query.filter_by(
                student_id=current_user.id,
                challenge_type="Phishing Detective",
            )
            .order_by(ChallengeAttempt.attempted_at.desc())
            .limit(10)
            .all()
        )
    except SQLAlchemyError:
        past_attempts = []

    return render_template(
        "phishing_challenge.html",
        cases=cases,
        submitted_answers=submitted_answers,
        results=results,
        score=score,
        past_attempts=past_attempts,
    )


@app.route("/quiz")
@student_required
def quiz_arena():
    """Cyber Quiz Arena displaying topic-wise quizzes, custom quizzes, and PostgreSQL history."""
    try:
        lessons_list = Lesson.query.filter_by(is_published=True).order_by(Lesson.id.asc()).all()
        custom_quiz_rows = (
            Quiz.query.filter(Quiz.is_published.is_(True), Quiz.lesson_id.is_(None))
            .order_by(Quiz.id.asc())
            .all()
        )
        attempts = (
            QuizAttempt.query.filter_by(student_id=current_user.id)
            .order_by(QuizAttempt.attempted_at.desc())
            .all()
        )
    except SQLAlchemyError:
        flash("Unable to load quizzes from PostgreSQL. Run `python init_db.py` and `python seed_db.py`.", "error")
        lessons_list = []
        custom_quiz_rows = []
        attempts = []

    attempts_by_topic: dict[str, list[QuizAttempt]] = {}
    for attempt in attempts:
        attempts_by_topic.setdefault(attempt.topic, []).append(attempt)

    quiz_cards = []
    for lesson in lessons_list:
        if not lesson.questions:
            continue
        topic_attempts = attempts_by_topic.get(lesson.topic, [])
        best_pct = max((a.percentage for a in topic_attempts), default=None)
        quiz_cards.append(
            {
                "lesson": lesson,
                "question_count": len(lesson.questions),
                "attempt_count": len(topic_attempts),
                "best_pct": best_pct,
            }
        )

    custom_quiz_cards = []
    for cq in custom_quiz_rows:
        if not cq.questions:
            continue
        cq_attempts = [a for a in attempts if a.quiz_id == cq.id]
        best_pct = max((a.percentage for a in cq_attempts), default=None)
        custom_quiz_cards.append(
            {
                "quiz": cq,
                "question_count": len(cq.questions),
                "attempt_count": len(cq_attempts),
                "best_pct": best_pct,
            }
        )

    return render_template(
        "quiz_arena.html",
        quiz_cards=quiz_cards,
        custom_quiz_cards=custom_quiz_cards,
        recent_attempts=attempts[:10],
    )


def _grade_and_render_quiz(questions, quiz_title: str, quiz_topic: str, instructions: str, post_action: str, restart_url: str, lesson=None, quiz_obj=None):
    """Shared server-side MCQ quiz runner ensuring answers stay hidden before submission."""
    selected_answers: dict[int, str] = {}
    results = None
    score = None
    percentage = None

    if request.method == "POST":
        missing = False
        for question in questions:
            chosen = request.form.get(f"q_{question.id}", "").strip().upper()
            if chosen not in ("A", "B", "C", "D"):
                missing = True
            else:
                selected_answers[question.id] = chosen

        if missing:
            flash("Please answer all questions before submitting the quiz.", "warning")
        else:
            score = 0
            results = []
            for question in questions:
                chosen = selected_answers[question.id]
                is_correct = chosen == question.correct_answer
                if is_correct:
                    score += 1
                results.append(
                    {
                        "question": question,
                        "chosen_letter": chosen,
                        "chosen_text": question.get_option_text(chosen),
                        "correct_letter": question.correct_answer,
                        "correct_text": question.get_option_text(question.correct_answer),
                        "is_correct": is_correct,
                    }
                )

            total_q = len(questions)
            percentage = round((score / total_q) * 100, 1)

            try:
                attempt = QuizAttempt(
                    student_id=current_user.id,
                    lesson_id=lesson.id if lesson else None,
                    quiz_id=quiz_obj.id if quiz_obj else None,
                    topic=quiz_topic,
                    score=score,
                    total_questions=total_q,
                    percentage=percentage,
                )
                db.session.add(attempt)
                db.session.commit()
                flash(
                    f"Quiz saved! Score: {score}/{total_q} ({percentage}%).",
                    "success",
                )
            except SQLAlchemyError:
                db.session.rollback()
                flash("Quiz graded, but could not save your attempt to PostgreSQL.", "error")

    safe_questions_data = [
        {
            "id": q.id,
            "question": q.question,
            "options": [
                {"letter": "A", "text": q.option_a},
                {"letter": "B", "text": q.option_b},
                {"letter": "C", "text": q.option_c},
                {"letter": "D", "text": q.option_d},
            ],
        }
        for q in questions
    ]

    return render_template(
        "quiz_take.html",
        lesson=lesson,
        quiz_obj=quiz_obj,
        quiz_title=quiz_title,
        quiz_topic=quiz_topic,
        quiz_instructions=instructions,
        post_action=post_action,
        restart_url=restart_url,
        questions=questions,
        questions_data=safe_questions_data,
        selected_answers=selected_answers,
        results=results,
        score=score,
        percentage=percentage,
    )


@app.route("/quiz/<int:lesson_id>", methods=["GET", "POST"])
@app.route("/quiz/<int:lesson_id>/submit", methods=["POST"])
@student_required
def take_quiz(lesson_id: int):
    """Serve lesson quiz questions without exposing answers and grade strictly on the server."""
    try:
        lesson = db.session.get(Lesson, lesson_id)
    except SQLAlchemyError:
        flash("Database error while loading quiz.", "error")
        return redirect(url_for("quiz_arena"))

    if lesson is None or not lesson.is_published or not lesson.questions:
        flash("No quiz questions found for this lesson yet.", "warning")
        return redirect(url_for("quiz_arena"))

    linked_quiz = Quiz.query.filter_by(lesson_id=lesson.id).first()
    instructions = (
        linked_quiz.instructions
        if linked_quiz and linked_quiz.instructions
        else (lesson.quiz_instructions or "Choose the best answer per question.")
    )
    return _grade_and_render_quiz(
        questions=lesson.questions,
        quiz_title=f"{lesson.title} Quiz",
        quiz_topic=lesson.topic,
        instructions=instructions,
        post_action=url_for("take_quiz", lesson_id=lesson.id),
        restart_url=url_for("take_quiz", lesson_id=lesson.id),
        lesson=lesson,
        quiz_obj=linked_quiz,
    )


@app.route("/quiz/custom/<int:quiz_id>", methods=["GET", "POST"])
@student_required
def take_custom_quiz(quiz_id: int):
    """Serve an Admin-created custom quiz without exposing correct answers before submit."""
    try:
        quiz_obj = db.session.get(Quiz, quiz_id)
    except SQLAlchemyError:
        flash("Database error while loading quiz.", "error")
        return redirect(url_for("quiz_arena"))

    if quiz_obj is None or not quiz_obj.is_published or not quiz_obj.questions:
        flash("Quiz not found or currently unpublished.", "warning")
        return redirect(url_for("quiz_arena"))

    return _grade_and_render_quiz(
        questions=quiz_obj.questions,
        quiz_title=quiz_obj.title,
        quiz_topic=quiz_obj.topic,
        instructions=quiz_obj.instructions,
        post_action=url_for("take_custom_quiz", quiz_id=quiz_obj.id),
        restart_url=url_for("take_custom_quiz", quiz_id=quiz_obj.id),
        lesson=None,
        quiz_obj=quiz_obj,
    )


@app.route("/report")
@student_required
def learning_report():
    """Smart Learning Report generated from real PostgreSQL records."""
    try:
        metrics = build_student_learning_metrics(current_user.id)
    except SQLAlchemyError:
        flash("Unable to generate learning report from PostgreSQL right now.", "error")
        return redirect(url_for("dashboard"))

    return render_template("report.html", student=current_user, metrics=metrics)


# Only start the built-in server locally; Vercel imports `app` via api/index.py.
if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    port = int(os.getenv("PORT", "5000"))
    app.run(debug=debug_mode, port=port)
