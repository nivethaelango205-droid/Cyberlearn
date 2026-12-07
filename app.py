"""
CyberLearn - Main Flask Application
-----------------------------------
Full-stack backend powered by Flask, Flask-Login, Flask-WTF (CSRF),
Flask-Migrate, SQLAlchemy, and Neon PostgreSQL.
"""

from collections import defaultdict
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import time
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import (
    Flask,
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
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from models import (
    ChallengeAttempt,
    Lesson,
    PasswordResetToken,
    QuizAttempt,
    QuizQuestion,
    Student,
    StudentProgress,
    db,
)
from seed_db import PHISHING_CHALLENGE_CASES

# Load project-root .env explicitly before initializing Flask or SQLAlchemy
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.is_file():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

app = Flask(__name__)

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

engine_options: dict = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}
if database_configured and ".neon.tech" in raw_database_url and "sslmode=" not in raw_database_url:
    engine_options["connect_args"] = {"sslmode": "require"}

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


@login_manager.user_loader
def load_user(user_id: str) -> Student | None:
    """Load the logged-in student from PostgreSQL for Flask-Login."""
    if not is_database_ready():
        return None
    try:
        return db.session.get(Student, int(user_id))
    except (ValueError, TypeError, SQLAlchemyError):
        return None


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
    """Validate all student registration inputs on the server."""
    errors: dict[str, str] = {}

    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2 or len(full_name) > 100:
        errors["full_name"] = "Full name must be between 2 and 100 characters."

    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 254 or not EMAIL_REGEX.match(email):
        errors["email"] = "Please enter a valid email address."

    if not college_name:
        errors["college_name"] = "College name is required."
    elif len(college_name) < 2 or len(college_name) > 150:
        errors["college_name"] = "College name must be between 2 and 150 characters."

    if not department:
        errors["department"] = "Department is required."
    elif len(department) < 2 or len(department) > 100:
        errors["department"] = "Department must be between 2 and 100 characters."

    if not year_of_study:
        errors["year_of_study"] = "Please select your year of study."
    elif year_of_study not in YEAR_OF_STUDY_OPTIONS:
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
    all_lessons = Lesson.query.order_by(Lesson.id.asc()).all()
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
    }


# ==============================================================================
# Public Routes (Homepage, About, Tracks, Awareness Lab, Auth)
# ==============================================================================

@app.route("/")
def home():
    """Render the CyberLearn homepage."""
    return render_template("index.html", tracks=LEARNING_TRACKS)


@app.route("/tracks")
def tracks():
    """Navigate cleanly to the learning tracks section or Learning Hub."""
    if current_user.is_authenticated:
        return redirect(url_for("lessons"))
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
    """Handle student registration with server-side validation and Werkzeug hashing."""
    if current_user.is_authenticated:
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

                        flash("Registration successful! Please log in with your credentials.", "success")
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
    """Authenticate a student using Flask-Login and rate limiting."""
    if current_user.is_authenticated:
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
                    student = Student.query.filter(
                        func.lower(Student.email) == email
                    ).first()
                    if student and student.check_password(password):
                        clear_failed_logins(email)
                        # Regenerate session & rotate CSRF token before authenticating
                        session.clear()
                        g.pop("csrf_token", None)
                        generate_csrf()
                        login_user(student, remember=remember)

                        flash(f"Welcome back, {student.full_name}!", "success")
                        if is_safe_redirect_url(next_url):
                            return redirect(next_url)
                        return redirect(url_for("dashboard"))

                    record_failed_login(email)
                    flash("Invalid email or password.", "error")
                except SQLAlchemyError:
                    flash(
                        "Could not reach PostgreSQL. Verify DATABASE_URL and ensure tables exist (python init_db.py).",
                        "error",
                    )

    return render_template("login.html", errors=errors, form_data=form_data, next_url=next_url)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """End the current student's Flask-Login session safely."""
    logout_user()
    session.clear()
    g.pop("csrf_token", None)
    flash("You have been logged out securely.", "success")
    return redirect(url_for("login"))


# ==============================================================================
# Protected Student Routes (Dashboard, Profile, Lessons, Challenge, Quiz, Report)
# ==============================================================================

@app.route("/dashboard")
@login_required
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
        }
    return render_template("dashboard.html", student=current_user, metrics=metrics)


@app.route("/profile")
@login_required
def profile():
    """Display the logged-in student's profile from PostgreSQL."""
    return render_template(
        "profile.html",
        student=current_user,
        year_options=YEAR_OF_STUDY_OPTIONS,
        errors={},
    )


@app.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    """Validate and save edits to the logged-in student's own profile."""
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


@app.route("/lessons")
@login_required
def lessons():
    """Cyber Safety Learning Hub listing all PostgreSQL lessons and progress."""
    selected_topic = request.args.get("topic", "").strip()
    try:
        all_lessons = Lesson.query.order_by(Lesson.id.asc()).all()
        topics = sorted({lesson.topic for lesson in all_lessons})
        filtered_lessons = (
            [l for l in all_lessons if l.topic == selected_topic]
            if selected_topic
            else all_lessons
        )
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
        topics = []
        filtered_lessons = []
        completed_ids = set()

    return render_template(
        "lessons.html",
        lessons=filtered_lessons,
        topics=topics,
        selected_topic=selected_topic,
        completed_ids=completed_ids,
        total_count=len(all_lessons),
        completed_count=len(completed_ids),
    )


@app.route("/lessons/<int:lesson_id>")
@app.route("/lesson/<int:lesson_id>")
@login_required
def lesson_detail(lesson_id: int):
    """Display a PostgreSQL lesson with Previous/Next navigation and completion status."""
    try:
        all_lessons = Lesson.query.order_by(Lesson.id.asc()).all()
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

    return render_template(
        "lesson_detail.html",
        lesson=lesson,
        sections=lesson.get_sections(),
        is_completed=is_completed,
        progress=progress,
        question_count=len(lesson.questions),
        prev_lesson=prev_lesson,
        next_lesson=next_lesson,
    )


@app.route("/lessons/<int:lesson_id>/complete", methods=["POST"])
@app.route("/lesson/<int:lesson_id>/complete", methods=["POST"])
@login_required
def complete_lesson(lesson_id: int):
    """Save lesson completion in PostgreSQL without creating duplicate progress rows."""
    try:
        lesson = db.session.get(Lesson, lesson_id)
        if lesson is None:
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
@login_required
def phishing_challenge():
    """Phishing Detective Challenge graded on the server using safe fictional messages."""
    submitted_answers: dict[int, str] = {}
    results = None
    score = None

    if request.method == "POST":
        missing = False
        for case in PHISHING_CHALLENGE_CASES:
            choice = request.form.get(f"case_{case['id']}", "").strip().lower()
            if choice not in ("suspicious", "legitimate"):
                missing = True
            else:
                submitted_answers[case["id"]] = choice

        if missing:
            flash("Please classify all 5 fictional messages as Suspicious or Legitimate before submitting.", "warning")
        else:
            correct_count = 0
            results = []
            for case in PHISHING_CHALLENGE_CASES:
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
            total_questions = len(PHISHING_CHALLENGE_CASES)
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
                    "success" if score >= 4 else "warning",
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
        cases=PHISHING_CHALLENGE_CASES,
        submitted_answers=submitted_answers,
        results=results,
        score=score,
        past_attempts=past_attempts,
    )


@app.route("/quiz")
@login_required
def quiz_arena():
    """Cyber Quiz Arena displaying topic-wise quizzes and PostgreSQL quiz history."""
    try:
        lessons_list = Lesson.query.order_by(Lesson.id.asc()).all()
        attempts = (
            QuizAttempt.query.filter_by(student_id=current_user.id)
            .order_by(QuizAttempt.attempted_at.desc())
            .all()
        )
    except SQLAlchemyError:
        flash("Unable to load quizzes from PostgreSQL. Run `python init_db.py` and `python seed_db.py`.", "error")
        lessons_list = []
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

    return render_template(
        "quiz_arena.html",
        quiz_cards=quiz_cards,
        recent_attempts=attempts[:10],
    )


@app.route("/quiz/<int:lesson_id>", methods=["GET", "POST"])
@app.route("/quiz/<int:lesson_id>/submit", methods=["POST"])
@login_required
def take_quiz(lesson_id: int):
    """
    Serve quiz questions (without exposing correct answers) and grade submissions
    strictly on the server before saving QuizAttempt to PostgreSQL.
    """
    try:
        lesson = db.session.get(Lesson, lesson_id)
    except SQLAlchemyError:
        flash("Database error while loading quiz.", "error")
        return redirect(url_for("quiz_arena"))

    if lesson is None or not lesson.questions:
        flash("No quiz questions found for this lesson yet.", "warning")
        return redirect(url_for("quiz_arena"))

    questions = lesson.questions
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
                    lesson_id=lesson.id,
                    topic=lesson.topic,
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

    # Never expose `correct_answer` or `explanation` to client JS prior to submission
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
        questions=questions,
        questions_data=safe_questions_data,
        selected_answers=selected_answers,
        results=results,
        score=score,
        percentage=percentage,
    )


@app.route("/report")
@login_required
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
    app.run(debug=debug_mode, port=5000)
