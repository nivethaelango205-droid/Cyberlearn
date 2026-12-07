"""
CyberLearn - SQLAlchemy Database Models
---------------------------------------
Defines all 7 PostgreSQL tables, relationships, constraints, and security helpers:
1. Student             - Registered student accounts (Flask-Login UserMixin)
2. Lesson              - Cyber Safety Learning Hub lessons
3. QuizQuestion        - Topic-wise multiple-choice quiz questions
4. QuizAttempt         - Student quiz attempt scores & percentages
5. ChallengeAttempt    - Student Phishing Detective challenge scores
6. StudentProgress     - Student lesson completion records
7. PasswordResetToken  - Hashed, expiring password-reset tokens
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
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

    def __repr__(self) -> str:
        return f"<Student id={self.id} email={self.email!r}>"


class Lesson(db.Model):
    """Educational cybersecurity lesson stored in PostgreSQL."""

    __tablename__ = "lessons"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), unique=True, nullable=False)
    topic = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    lesson_content = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False, default="Beginner")
    estimated_minutes = db.Column(db.Integer, nullable=False, default=15)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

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


class QuizQuestion(db.Model):
    """Multiple-choice question linked to a topic and optionally a specific lesson."""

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
    topic = db.Column(db.String(80), nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(255), nullable=False)
    option_b = db.Column(db.String(255), nullable=False)
    option_c = db.Column(db.String(255), nullable=False)
    option_d = db.Column(db.String(255), nullable=False)
    correct_answer = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False)

    lesson = db.relationship("Lesson", back_populates="questions")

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
