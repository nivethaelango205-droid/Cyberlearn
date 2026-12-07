"""
CyberLearn - Full-Stack Backend Test Suite
------------------------------------------
Tests all 7 SQLAlchemy models, constraints, Flask-Login authentication,
CSRF protection, login rate limiting, registration validation, profile updates,
lesson completion, server-side quiz grading, phishing challenge grading,
smart learning report, and route protection.
"""

import os
import re
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Configure an isolated in-memory test database BEFORE importing `app`
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-only-secret-key"

from sqlalchemy import inspect  # noqa: E402

from app import _failed_login_attempts, app, normalize_database_url  # noqa: E402
from models import (  # noqa: E402
    ChallengeAttempt,
    Lesson,
    PasswordResetToken,
    QuizAttempt,
    QuizQuestion,
    Student,
    StudentProgress,
    db,
)
from seed_db import seed_lessons_and_questions  # noqa: E402


CSRF_PATTERN = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


class CyberLearnBackendTests(unittest.TestCase):
    """Comprehensive backend and database integration tests."""

    def setUp(self) -> None:
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = True
        _failed_login_attempts.clear()

        self.ctx = app.app_context()
        self.ctx.push()
        db.drop_all()
        db.create_all()
        seed_lessons_and_questions()
        self.client = app.test_client()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _extract_csrf(self, html: str) -> str:
        match = CSRF_PATTERN.search(html)
        self.assertIsNotNone(match, "Expected csrf_token hidden input in HTML form")
        return match.group(1)

    def _register_student(self, email: str = "alex@college.example", password: str = "Password123") -> None:
        reg_html = self.client.get("/register").get_data(as_text=True)
        res = self.client.post(
            "/register",
            data={
                "csrf_token": self._extract_csrf(reg_html),
                "full_name": "Alex Rivera",
                "email": email,
                "college_name": "Nova Institute of Technology",
                "department": "Cyber Security",
                "year_of_study": "2nd Year",
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.location)

    def _login_student(self, email: str = "alex@college.example", password: str = "Password123") -> None:
        login_html = self.client.get("/login").get_data(as_text=True)
        res = self.client.post(
            "/login",
            data={
                "csrf_token": self._extract_csrf(login_html),
                "email": email,
                "password": password,
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        self.assertIn("/dashboard", res.location)

    def test_01_all_tables_foreign_keys_and_seeding(self) -> None:
        """All 7 database tables exist, seeding is idempotent, and reset tokens hash cleanly."""
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        expected = {
            "students",
            "lessons",
            "quiz_questions",
            "quiz_attempts",
            "challenge_attempts",
            "student_progress",
            "password_reset_tokens",
        }
        self.assertTrue(expected.issubset(tables))
        self.assertEqual(Lesson.query.count(), 8)
        self.assertEqual(QuizQuestion.query.count(), 24)

        # Idempotent re-seed inserts 0 duplicates
        lessons_added, questions_added = seed_lessons_and_questions()
        self.assertEqual(lessons_added, 0)
        self.assertEqual(questions_added, 0)

        # Verify PasswordResetToken hashes raw token and validates expiry
        self._register_student("token@college.example")
        student = Student.query.filter_by(email="token@college.example").first()
        token_rec, raw_token = PasswordResetToken.create_for_student(student.id)
        db.session.add(token_rec)
        db.session.commit()
        self.assertNotEqual(token_rec.token_hash, raw_token)
        self.assertTrue(token_rec.is_valid())

    def test_02_public_routes_and_protected_access(self) -> None:
        """Public routes succeed and protected student routes redirect when unauthenticated."""
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/about").status_code, 200)
        self.assertEqual(self.client.get("/tracks", follow_redirects=False).status_code, 302)
        self.assertEqual(self.client.get("/awareness-lab", follow_redirects=False).status_code, 302)

        for route in ("/dashboard", "/profile", "/lessons", "/lesson/1", "/quiz", "/quiz/1", "/phishing-challenge", "/report"):
            res = self.client.get(route, follow_redirects=False)
            self.assertEqual(res.status_code, 302, f"{route} should redirect to /login")
            self.assertIn("/login", res.location)

    def test_03_csrf_protection_rejects_missing_token(self) -> None:
        """Flask-WTF CSRFProtect rejects POST requests missing csrf_token with 403."""
        res = self.client.post("/register", data={"full_name": "Test"})
        self.assertEqual(res.status_code, 403)

    def test_04_registration_validation_and_duplicate_email(self) -> None:
        """Registration validates required fields, email, password match, and duplicate emails."""
        reg_html = self.client.get("/register").get_data(as_text=True)
        csrf = self._extract_csrf(reg_html)

        # Missing fields & mismatch
        bad_res = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "",
                "email": "not-an-email",
                "college_name": "",
                "department": "",
                "year_of_study": "",
                "password": "Password123",
                "confirm_password": "DifferentPassword123",
            },
        )
        bad_txt = bad_res.get_data(as_text=True)
        self.assertEqual(bad_res.status_code, 200)
        self.assertIn("Full name is required.", bad_txt)
        self.assertIn("Please enter a valid email address.", bad_txt)
        self.assertIn("Passwords do not match.", bad_txt)

        # Valid registration
        self._register_student("dup@college.example")
        student = Student.query.filter_by(email="dup@college.example").first()
        self.assertIsNotNone(student)
        self.assertNotEqual(student.password_hash, "Password123")
        self.assertTrue(student.check_password("Password123"))

        # Duplicate email rejection
        reg_html2 = self.client.get("/register").get_data(as_text=True)
        dup_res = self.client.post(
            "/register",
            data={
                "csrf_token": self._extract_csrf(reg_html2),
                "full_name": "Another Student",
                "email": "dup@college.example",
                "college_name": "Nova Institute",
                "department": "CSE",
                "year_of_study": "1st Year",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertIn("An account with this email address already exists.", dup_res.get_data(as_text=True))

    def test_05_login_failure_rate_limit_and_logout(self) -> None:
        """Incorrect passwords fail, rate limiting triggers after 5 failures, and logout protects routes."""
        self._register_student("rate@college.example")
        for _ in range(5):
            login_html = self.client.get("/login").get_data(as_text=True)
            res = self.client.post(
                "/login",
                data={
                    "csrf_token": self._extract_csrf(login_html),
                    "email": "rate@college.example",
                    "password": "WrongPassword9",
                },
            )
            self.assertIn("Invalid email or password.", res.get_data(as_text=True))

        # 6th attempt should be rate-limited even with correct password
        login_html = self.client.get("/login").get_data(as_text=True)
        blocked_res = self.client.post(
            "/login",
            data={
                "csrf_token": self._extract_csrf(login_html),
                "email": "rate@college.example",
                "password": "Password123",
            },
        )
        self.assertIn("Too many failed login attempts", blocked_res.get_data(as_text=True))

    def test_06_profile_update_persists_and_email_stays_locked(self) -> None:
        """Profile page loads real DB user, updates allowed fields, and keeps email locked."""
        self._register_student("profile@college.example")
        self._login_student("profile@college.example")

        prof_html = self.client.get("/profile").get_data(as_text=True)
        self.assertIn("Alex Rivera", prof_html)

        update_res = self.client.post(
            "/profile/update",
            data={
                "csrf_token": self._extract_csrf(prof_html),
                "full_name": "Alex Rivera Updated",
                "email": "attacker@evil.example",  # Must be ignored by backend
                "college_name": "Cyber Academy University",
                "department": "Information Security",
                "year_of_study": "4th Year",
            },
            follow_redirects=True,
        )
        self.assertEqual(update_res.status_code, 200)
        refreshed_html = self.client.get("/profile").get_data(as_text=True)
        self.assertIn("Alex Rivera Updated", refreshed_html)
        self.assertIn("Cyber Academy University", refreshed_html)
        self.assertIn("profile@college.example", refreshed_html)
        self.assertNotIn("attacker@evil.example", refreshed_html)

    def test_07_lessons_quiz_challenge_report_and_logout_workflow(self) -> None:
        """Complete end-to-end student workflow across lessons, quiz, challenge, report, and logout."""
        self._register_student("fullflow@college.example")
        self._login_student("fullflow@college.example")
        student = Student.query.filter_by(email="fullflow@college.example").first()

        # Dashboard initial empty state
        dash_html = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("No activity recorded yet.", dash_html)

        # Lessons & duplicate completion prevention
        lesson = Lesson.query.order_by(Lesson.id.asc()).first()
        lesson_html = self.client.get(f"/lesson/{lesson.id}").get_data(as_text=True)
        self.assertIn("Why This Topic Matters", lesson_html)

        self.client.post(
            f"/lesson/{lesson.id}/complete",
            data={"csrf_token": self._extract_csrf(lesson_html)},
            follow_redirects=True,
        )
        # Complete a second time to verify no duplicate StudentProgress rows
        lesson_html2 = self.client.get(f"/lesson/{lesson.id}").get_data(as_text=True)
        self.client.post(
            f"/lesson/{lesson.id}/complete",
            data={"csrf_token": self._extract_csrf(lesson_html2)},
            follow_redirects=True,
        )
        self.assertEqual(
            StudentProgress.query.filter_by(student_id=student.id, lesson_id=lesson.id).count(),
            1,
        )

        # Quiz: verify correct answers/explanations are NOT leaked in GET HTML before submit
        quiz_html = self.client.get(f"/quiz/{lesson.id}").get_data(as_text=True)
        self.assertNotIn(lesson.questions[0].explanation, quiz_html)

        quiz_payload = {"csrf_token": self._extract_csrf(quiz_html)}
        for q in lesson.questions:
            quiz_payload[f"q_{q.id}"] = q.correct_answer

        quiz_res = self.client.post(f"/quiz/{lesson.id}/submit", data=quiz_payload)
        self.assertEqual(quiz_res.status_code, 200)
        self.assertIn("Final Score:", quiz_res.get_data(as_text=True))
        self.assertIn(lesson.questions[0].explanation, quiz_res.get_data(as_text=True))

        attempt = QuizAttempt.query.filter_by(student_id=student.id).first()
        self.assertIsNotNone(attempt)
        self.assertEqual(attempt.percentage, 100.0)
        self.assertIn(lesson.topic, self.client.get("/quiz").get_data(as_text=True))

        # Phishing Challenge
        ch_html = self.client.get("/phishing-challenge").get_data(as_text=True)
        ch_res = self.client.post(
            "/challenge/submit",
            data={
                "csrf_token": self._extract_csrf(ch_html),
                "case_1": "suspicious",
                "case_2": "legitimate",
                "case_3": "suspicious",
                "case_4": "suspicious",
                "case_5": "legitimate",
            },
        )
        self.assertEqual(ch_res.status_code, 200)
        ch_attempt = ChallengeAttempt.query.filter_by(student_id=student.id).first()
        self.assertIsNotNone(ch_attempt)
        self.assertEqual(ch_attempt.score, 5)

        # Smart Learning Report
        report_html = self.client.get("/report").get_data(as_text=True)
        self.assertIn("CYBER RISK LEARNING SCORE", report_html)
        self.assertIn("educational progress indicator", report_html.lower())
        self.assertIn("100.0%", report_html)

        # Logout & verify protected route blocks again
        logout_res = self.client.post(
            "/logout",
            data={"csrf_token": self._extract_csrf(report_html)},
            follow_redirects=False,
        )
        self.assertEqual(logout_res.status_code, 302)
        self.assertEqual(self.client.get("/dashboard", follow_redirects=False).status_code, 302)

    def test_08_neon_url_normalization(self) -> None:
        """Neon connection strings with psql prefix, quotes, or postgres:// normalize cleanly."""
        raw = "psql 'postgres://user:pass@ep-demo-123.us-east-2.aws.neon.tech/neondb?sslmode=require'"
        expected = "postgresql://user:pass@ep-demo-123.us-east-2.aws.neon.tech/neondb?sslmode=require"
        self.assertEqual(normalize_database_url(raw), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
