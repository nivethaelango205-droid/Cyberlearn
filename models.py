"""
CyberLearn - SQLAlchemy Database Models
---------------------------------------
Defines all 7 PostgreSQL tables, relationships, constraints, and security helpers:
1. Student             - Registered student accounts (Flask-Login UserMixin)
2. Admin               - Authorized platform administrators (role-based Flask-Login)
3. Course              - Structured cybersecurity courses & categories
4. Lesson              - Cyber Safety Learning Hub lessons
5. Quiz                - Topic or custom assessment definitions & instructions
6. QuizQuestion        - Multiple-choice quiz questions
7. QuizAttempt         - Student quiz attempt scores & percentages
8. ChallengeAttempt    - Student Phishing Detective challenge scores
9. StudentProgress     - Student lesson completion records
10. PasswordResetToken - Hashed, expiring password-reset tokens
11. AwarenessActivity  - Safe fictional phishing & awareness lab scenarios
12. PlatformSetting    - Configurable website title, tagline, and notices
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class Student(UserMixin, db.Model):
    """Registered CyberLearn student account."""

    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    college_name = db.Column(db.String(150), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    year_of_study = db.Column(db.String(30), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    quiz_attempts = db.relationship(
        "QuizAttempt",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    challenge_attempts = db.relationship(
        "ChallengeAttempt",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    progress_records = db.relationship(
        "StudentProgress",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reset_tokens = db.relationship(
        "PasswordResetToken",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store the student's password using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a plaintext password against the stored password hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin_account(self) -> bool:
        return False

    def __repr__(self) -> str:
        return f"<Student id={self.id} email={self.email!r}>"


class Admin(UserMixin, db.Model):
    """Authorized CyberLearn administrator stored in PostgreSQL."""

    __tablename__ = "admins"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    role = db.Column(db.String(40), nullable=False, default="super_admin")
    password_hash = db.Column(db.String(255), nullable=False)
    _active_flag = db.Column(
        "is_active",
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    @property
    def is_active(self) -> bool:
        return bool(self._active_flag)

    @is_active.setter
    def is_active(self, value: bool) -> None:
        self._active_flag = bool(value)

    @property
    def is_admin_account(self) -> bool:
        return True

    def get_id(self) -> str:
        """Prefix Admin session IDs to prevent collisions with Student IDs."""
        return f"admin:{self.id}"

    def set_password(self, raw_password: str) -> None:
        """Hash and store administrator password securely using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify plaintext password against stored administrator hash."""
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<Admin id={self.id} email={self.email!r} role={self.role!r}>"


class Course(db.Model):
    """High-level Cybersecurity course grouping lessons by category and level."""

    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), unique=True, nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, default="Core Security", index=True)
    level = db.Column(db.String(40), nullable=False, default="Beginner")
    description = db.Column(db.Text, nullable=False)
    thumbnail_url = db.Column(db.String(500), nullable=False, default="/static/images/hero-edtech-platform.svg")
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    lessons = db.relationship(
        "Lesson",
        back_populates="course",
        order_by="Lesson.id",
    )
    quizzes = db.relationship(
        "Quiz",
        back_populates="course",
        order_by="Quiz.id",
    )
    study_materials = db.relationship(
        "StudyMaterial",
        back_populates="course",
        order_by="StudyMaterial.id",
    )

    def __repr__(self) -> str:
        return f"<Course id={self.id} title={self.title!r}>"


class Lesson(db.Model):
    """Educational cybersecurity lesson stored in PostgreSQL."""

    __tablename__ = "lessons"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(150), unique=True, nullable=False)
    topic = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    lesson_content = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False, default="Beginner")
    estimated_minutes = db.Column(db.Integer, nullable=False, default=15)
    quiz_instructions = db.Column(db.Text, nullable=False, default="Read each scenario carefully and choose the safest cybersecurity answer.")
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    course = db.relationship("Course", back_populates="lessons")
    questions = db.relationship(
        "QuizQuestion",
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.id",
    )
    quiz_attempts = db.relationship(
        "QuizAttempt",
        back_populates="lesson",
    )
    progress_records = db.relationship(
        "StudentProgress",
        back_populates="lesson",
        cascade="all, delete-orphan",
    )

    def get_sections(self) -> dict:
        """Parse structured JSON lesson sections, or wrap plain text safely."""
        try:
            parsed = json.loads(self.lesson_content)
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, TypeError):
            pass

        return {
            "introduction": self.description,
            "objectives": [],
            "explanation": self.lesson_content,
            "examples": [],
            "safety_tips": [],
            "key_points": [],
        }

    def __repr__(self) -> str:
        return f"<Lesson id={self.id} title={self.title!r}>"


class Quiz(db.Model):
    """Managed quiz entity storing instructions, course/lesson link, and publish state."""

    __tablename__ = "quizzes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), unique=True, nullable=False)
    topic = db.Column(db.String(80), nullable=False, index=True)
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    instructions = db.Column(
        db.Text,
        nullable=False,
        default="Answer all multiple-choice questions carefully. Explanations appear immediately after submission.",
    )
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    course = db.relationship("Course", back_populates="quizzes")
    lesson = db.relationship("Lesson")
    questions = db.relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.id",
    )
    attempts = db.relationship("QuizAttempt", back_populates="quiz")

    def __repr__(self) -> str:
        return f"<Quiz id={self.id} title={self.title!r}>"


class QuizQuestion(db.Model):
    """Multiple-choice question linked to a topic and optionally a Lesson or Quiz."""

    __tablename__ = "quiz_questions"
    __table_args__ = (
        db.UniqueConstraint("topic", "question", name="uq_quiz_question_per_topic"),
        db.CheckConstraint("correct_answer IN ('A', 'B', 'C', 'D')", name="ck_valid_correct_answer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    topic = db.Column(db.String(80), nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(255), nullable=False)
    option_b = db.Column(db.String(255), nullable=False)
    option_c = db.Column(db.String(255), nullable=False)
    option_d = db.Column(db.String(255), nullable=False)
    correct_answer = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False)

    lesson = db.relationship("Lesson", back_populates="questions")
    quiz = db.relationship("Quiz", back_populates="questions")

    def get_options(self) -> list[tuple[str, str]]:
        """Return answer choices as (letter, text) pairs without exposing correct_answer."""
        return [
            ("A", self.option_a),
            ("B", self.option_b),
            ("C", self.option_c),
            ("D", self.option_d),
        ]

    def get_option_text(self, letter: str) -> str:
        """Look up the readable option text for A/B/C/D."""
        mapping = {
            "A": self.option_a,
            "B": self.option_b,
            "C": self.option_c,
            "D": self.option_d,
        }
        return mapping.get((letter or "").upper(), "")

    def __repr__(self) -> str:
        return f"<QuizQuestion id={self.id} topic={self.topic!r}>"


class QuizAttempt(db.Model):
    """Records a student's completed quiz attempt, score, and percentage."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (
        db.CheckConstraint("score >= 0 AND total_questions > 0", name="ck_quiz_score_bounds"),
        db.CheckConstraint("percentage >= 0.0 AND percentage <= 100.0", name="ck_quiz_pct_bounds"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    topic = db.Column(db.String(80), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    attempted_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    student = db.relationship("Student", back_populates="quiz_attempts")
    lesson = db.relationship("Lesson", back_populates="quiz_attempts")
    quiz = db.relationship("Quiz", back_populates="attempts")

    def __repr__(self) -> str:
        return f"<QuizAttempt id={self.id} student_id={self.student_id} topic={self.topic!r} score={self.score}/{self.total_questions}>"


class ChallengeAttempt(db.Model):
    """Records a student's interactive challenge attempt (e.g., Phishing Detective)."""

    __tablename__ = "challenge_attempts"
    __table_args__ = (
        db.CheckConstraint("score >= 0 AND total_questions > 0", name="ck_challenge_score_bounds"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    challenge_type = db.Column(db.String(80), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    attempted_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    student = db.relationship("Student", back_populates="challenge_attempts")

    @property
    def percentage(self) -> float:
        """Compute percentage accuracy for this challenge attempt."""
        return round((self.score / self.total_questions) * 100, 1) if self.total_questions else 0.0

    def __repr__(self) -> str:
        return f"<ChallengeAttempt id={self.id} type={self.challenge_type!r} score={self.score}/{self.total_questions}>"


class StudentProgress(db.Model):
    """Tracks whether a student has completed a given lesson."""

    __tablename__ = "student_progress"
    __table_args__ = (
        db.UniqueConstraint("student_id", "lesson_id", name="uq_student_lesson_progress"),
        db.CheckConstraint(
            "completion_status IN ('in_progress', 'completed')",
            name="ck_valid_completion_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    completion_status = db.Column(db.String(30), nullable=False, default="completed")
    completed_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=True,
    )

    student = db.relationship("Student", back_populates="progress_records")
    lesson = db.relationship("Lesson", back_populates="progress_records")

    def __repr__(self) -> str:
        return f"<StudentProgress student={self.student_id} lesson={self.lesson_id} status={self.completion_status!r}>"


class PasswordResetToken(db.Model):
    """Stores SHA-256 hashed, single-use, expiring password reset tokens."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    student = db.relationship("Student", back_populates="reset_tokens")

    @staticmethod
    def hash_raw_token(raw_token: str) -> str:
        """Hash a reset token using SHA-256 so plaintext tokens are never stored."""
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def create_for_student(cls, student_id: int, ttl_minutes: int = 30) -> tuple["PasswordResetToken", str]:
        """Generate a cryptographic token, store only its hash, and return (model, raw_token)."""
        raw_token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        record = cls(
            student_id=student_id,
            token_hash=cls.hash_raw_token(raw_token),
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
        return record, raw_token

    def is_valid(self) -> bool:
        """Check that the token has not been used or expired."""
        if self.used_at is not None:
            return False
        now = datetime.now(timezone.utc)
        exp = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=timezone.utc)
        return now < exp

    def __repr__(self) -> str:
        return f"<PasswordResetToken id={self.id} student_id={self.student_id}>"


# ==============================================================================
# Cybersecurity Learning Domain Models (10 Modules, 80 Lessons, Gamification)
# ==============================================================================


class CyberModule(db.Model):
    """Structured Cybersecurity learning module (Beginner -> Intermediate -> Advanced)."""

    __tablename__ = "cybersecurity_modules"

    id = db.Column(db.Integer, primary_key=True)
    module_number = db.Column(db.Integer, unique=True, nullable=False, index=True)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    level = db.Column(db.String(40), nullable=False)
    learning_path = db.Column(db.String(30), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=90)
    interactive_tool = db.Column(db.String(40), nullable=False, default="none")

    lessons = db.relationship(
        "CyberLesson",
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="CyberLesson.lesson_number",
    )


class CyberLesson(db.Model):
    """Individual beginner-friendly cybersecurity lesson with structured rich JSON content."""

    __tablename__ = "cybersecurity_lessons"
    __table_args__ = (
        db.UniqueConstraint("module_id", "lesson_number", name="uq_cyber_module_lesson_num"),
    )

    id = db.Column(db.Integer, primary_key=True)
    module_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_number = db.Column(db.Integer, nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    level = db.Column(db.String(40), nullable=False)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=12)
    content_json = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, index=True)

    module = db.relationship("CyberModule", back_populates="lessons")

    def get_content(self) -> dict:
        """Parse structured 15-point lesson JSON cleanly."""
        try:
            data = json.loads(self.content_json)
            if isinstance(data, dict):
                return data
        except (ValueError, TypeError):
            pass
        return {}


class CyberLessonProgress(db.Model):
    """Tracks per-student completion status for each cybersecurity lesson."""

    __tablename__ = "cybersecurity_lesson_progress"
    __table_args__ = (
        db.UniqueConstraint("student_id", "lesson_id", name="uq_cyber_student_lesson_progress"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    completed = db.Column(db.Boolean, nullable=False, default=True)
    completed_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CyberQuizQuestion(db.Model):
    """Multi-format quiz question belonging to a Cybersecurity lesson or module assessment."""

    __tablename__ = "cybersecurity_quiz_questions"

    id = db.Column(db.Integer, primary_key=True)
    module_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_lessons.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    scope = db.Column(db.String(20), nullable=False, default="lesson")  # 'lesson' or 'module'
    question_type = db.Column(db.String(20), nullable=False, default="mcq")
    question_text = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.Text, nullable=False, default="{}")
    correct_answer_json = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=1)

    def get_options(self) -> dict:
        try:
            data = json.loads(self.options_json)
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def get_correct_answer(self):
        try:
            return json.loads(self.correct_answer_json)
        except (ValueError, TypeError):
            return self.correct_answer_json


class CyberQuizAttempt(db.Model):
    """Saved attempt for a lesson quiz or module assessment (pass >= 70%)."""

    __tablename__ = "cybersecurity_quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    module_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_lessons.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scope = db.Column(db.String(20), nullable=False, default="lesson")
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    attempted_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CyberQuizAnswer(db.Model):
    """Per-question student response linked to a Cybersecurity quiz attempt."""

    __tablename__ = "cybersecurity_quiz_answers"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_quiz_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("cybersecurity_quiz_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_answer_json = db.Column(db.Text, nullable=False, default='""')
    is_correct = db.Column(db.Boolean, nullable=False, default=False)


class CyberUserBadge(db.Model):
    """Achievement badge earned by a student in the Cybersecurity domain."""

    __tablename__ = "cybersecurity_user_badges"
    __table_args__ = (
        db.UniqueConstraint("student_id", "badge_slug", name="uq_cyber_student_badge"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    badge_slug = db.Column(db.String(60), nullable=False)
    badge_title = db.Column(db.String(100), nullable=False)
    earned_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CyberUserXP(db.Model):
    """Aggregated XP and learning streak state per student."""

    __tablename__ = "cybersecurity_user_xp"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    total_xp = db.Column(db.Integer, nullable=False, default=0)
    streak_days = db.Column(db.Integer, nullable=False, default=0)
    last_activity_date = db.Column(db.String(20), nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AwarenessActivity(db.Model):
    """Safe, fictional phishing and cyber awareness challenge cases managed by Admin."""

    __tablename__ = "awareness_activities"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    activity_type = db.Column(db.String(40), nullable=False, default="phishing_example")
    channel = db.Column(db.String(50), nullable=False, default="Email")
    sender_label = db.Column(db.String(160), nullable=False)
    subject_line = db.Column(db.String(200), nullable=False)
    message_body = db.Column(db.Text, nullable=False)
    expected_verdict = db.Column(db.String(20), nullable=False, default="suspicious")
    warning_signs_json = db.Column(db.Text, nullable=False, default="[]")
    explanation = db.Column(db.Text, nullable=False)
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    @property
    def is_suspicious(self) -> bool:
        return (self.expected_verdict or "").strip().lower() == "suspicious"

    @property
    def warning_signs(self) -> list[str]:
        try:
            parsed = json.loads(self.warning_signs_json)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except (ValueError, TypeError):
            pass
        return []

    def to_challenge_dict(self) -> dict:
        """Expose safe dictionary format matching `PHISHING_CHALLENGE_CASES`."""
        sender_raw = (self.sender_label or "").strip()
        if "<" in sender_raw and sender_raw.endswith(">"):
            name_part, addr_part = sender_raw.rsplit("<", 1)
            sender_name = name_part.strip()
            sender_address = addr_part[:-1].strip()
        else:
            sender_name = sender_raw or "Fictional Sender"
            sender_address = "notice@cyberlearn.example"

        body_raw = self.message_body or ""
        link_preview = "Safe fictional training example."
        if "\n\nLink Preview:" in body_raw:
            body_text, preview_part = body_raw.split("\n\nLink Preview:", 1)
            body_raw = body_text.strip()
            link_preview = preview_part.strip()

        return {
            "id": self.id,
            "title": self.title,
            "activity_type": self.activity_type,
            "channel": self.channel,
            "sender_name": sender_name,
            "sender_address": sender_address,
            "subject": self.subject_line,
            "body": body_raw,
            "link_preview": link_preview,
            "is_suspicious": self.is_suspicious,
            "warning_signs": self.warning_signs,
            "explanation": self.explanation,
        }


class PlatformSetting(db.Model):
    """Persistent website & admin configuration stored in PostgreSQL."""

    __tablename__ = "platform_settings"

    id = db.Column(db.Integer, primary_key=True)
    site_name = db.Column(db.String(100), nullable=False, default="CYBERLEARN")
    tagline = db.Column(db.String(200), nullable=False, default="Learn Smart. Stay Safe. Be Cyber Aware.")
    support_email = db.Column(db.String(254), nullable=False, default="support@cyberlearn.example")
    announcement_banner = db.Column(db.String(300), nullable=False, default="")
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class StudyMaterial(db.Model):
    """Downloadable/readable cybersecurity study guides, cheat sheets, and checklists."""

    __tablename__ = "study_materials"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), unique=True, nullable=False)
    material_type = db.Column(db.String(50), nullable=False, default="Study Guide")
    description = db.Column(db.Text, nullable=False)
    content_text = db.Column(db.Text, nullable=False, default="")
    resource_url = db.Column(db.String(500), nullable=False, default="")
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lesson_id = db.Column(
        db.Integer,
        db.ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    course = db.relationship("Course", back_populates="study_materials")
    lesson = db.relationship("Lesson")

    def __repr__(self) -> str:
        return f"<StudyMaterial id={self.id} title={self.title!r}>"


class BeginnerStudyMaterial(db.Model):
    """Structured beginner-friendly study materials organized by foundational module."""

    __tablename__ = "beginner_study_materials"

    id = db.Column(db.Integer, primary_key=True)
    module_number = db.Column(db.Integer, nullable=False, index=True)
    module_title = db.Column(db.String(140), nullable=False, index=True)
    topic_order = db.Column(db.Integer, nullable=False, default=1)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), unique=True, nullable=False)
    summary = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False, default="Beginner")
    estimated_minutes = db.Column(db.Integer, nullable=False, default=6)
    content_body = db.Column(db.Text, nullable=False)
    key_concepts_json = db.Column(db.Text, nullable=False, default="[]")
    real_world_example = db.Column(db.Text, nullable=False, default="")
    safety_tip = db.Column(db.Text, nullable=False, default="")
    is_published = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def get_key_concepts(self) -> list[str]:
        """Return parsed key concept bullets safely."""
        try:
            parsed = json.loads(self.key_concepts_json)
            if isinstance(parsed, list):
                return [str(item) for item in parsed if str(item).strip()]
        except (ValueError, TypeError):
            pass
        return []

    def __repr__(self) -> str:
        return f"<BeginnerStudyMaterial id={self.id} module={self.module_number} title={self.title!r}>"
