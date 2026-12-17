"""
CyberLearn - Full-Stack Backend & PostgreSQL Werkzeug Auth Test Suite
--------------------------------------------------------------------
Tests:
1. All database tables, foreign keys, and idempotent seeding.
2. Public vs protected route redirect enforcement.
3. Flask-WTF CSRF protection across POST endpoints.
4. Student Registration validation, Werkzeug password hashing, and duplicate email checks.
5. Login (case-insensitive email, wrong password, unregistered email), rate limiting, and Logout.
6. Student profile persistence and email lock enforcement.
7. End-to-end Lessons, Quiz grading, Phishing Challenge, and Smart Report workflow.
8. Neon/PostgreSQL URL normalization.
9. Case-insensitive email authentication & unregistered email fail-closed behavior.
10. Forgot Password (`PasswordResetToken` SHA-256 hashing) & Password Reset workflow.
11. Multi-student session isolation (Student B only reads/updates own profile).
12. Fail-closed behavior when PostgreSQL database is unconfigured.
13-16. Cybersecurity Learning Domain seeding, sequential unlock, multi-format quizzes, XP, badges & certificates.
"""

import os
import re
import sys
from unittest.mock import patch
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Configure isolated in-memory test DB BEFORE importing `app`
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-only-secret-key"

from sqlalchemy import inspect  # noqa: E402

from app import _failed_login_attempts, app, normalize_database_url  # noqa: E402
from admin_routes import _admin_failed_attempts  # noqa: E402
from cyber_domain.service import seed_cybersecurity_domain  # noqa: E402
from models import (  # noqa: E402
    Admin,
    AwarenessActivity,
    BeginnerStudyMaterial,
    ChallengeAttempt,
    Course,
    CyberLesson,
    CyberLessonProgress,
    CyberModule,
    CyberQuizAttempt,
    CyberQuizQuestion,
    CyberUserBadge,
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
from seed_db import seed_lessons_and_questions  # noqa: E402


CSRF_PATTERN = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


class CyberLearnBackendTests(unittest.TestCase):
    """Comprehensive backend, Werkzeug PostgreSQL auth, and learning domain tests."""

    def setUp(self) -> None:
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = True
        _failed_login_attempts.clear()
        _admin_failed_attempts.clear()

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

    def _register_student(
        self,
        email: str = "alex@college.example",
        password: str = "Password123",
        full_name: str = "Alex Rivera",
    ) -> None:
        reg_html = self.client.get("/register").get_data(as_text=True)
        res = self.client.post(
            "/register",
            data={
                "csrf_token": self._extract_csrf(reg_html),
                "full_name": full_name,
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

    def _login_student(
        self,
        email: str = "alex@college.example",
        password: str = "Password123",
    ) -> None:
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

    def _register_and_login(
        self,
        email: str = "alex@college.example",
        password: str = "Password123",
        full_name: str = "Alex Rivera",
    ) -> None:
        self._register_student(email=email, password=password, full_name=full_name)
        self._login_student(email=email, password=password)

    def test_01_all_tables_foreign_keys_and_seeding(self) -> None:
        """All 7 core tables exist, seeding is idempotent, and reset tokens work."""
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

        lessons_added, questions_added = seed_lessons_and_questions()
        self.assertEqual(lessons_added, 0)
        self.assertEqual(questions_added, 0)

    def test_02_public_routes_and_protected_access(self) -> None:
        """Public routes succeed and protected student routes redirect when unauthenticated."""
        for pub in ("/", "/about", "/login", "/register", "/forgot-password"):
            self.assertEqual(self.client.get(pub).status_code, 200)

        for route in (
            "/dashboard",
            "/profile",
            "/lessons",
            "/lesson/1",
            "/quiz",
            "/quiz/1",
            "/phishing-challenge",
            "/report",
        ):
            res = self.client.get(route, follow_redirects=False)
            self.assertEqual(res.status_code, 302, f"{route} should redirect to /login")
            self.assertIn("/login", res.location)

    def test_03_csrf_protection_rejects_missing_token(self) -> None:
        """Flask-WTF CSRFProtect rejects POST requests missing csrf_token with 403."""
        res = self.client.post("/register", data={"full_name": "Test"})
        self.assertEqual(res.status_code, 403)

    def test_04_registration_validation_hash_and_duplicate_email(self) -> None:
        """Sign Up validates inputs, stores Werkzeug password hashes, and rejects duplicates."""
        reg_html = self.client.get("/register").get_data(as_text=True)
        csrf = self._extract_csrf(reg_html)

        bad_res = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "",
                "email": "not-an-email",
                "password": "short",
                "confirm_password": "DifferentPassword123",
            },
        )
        bad_txt = bad_res.get_data(as_text=True)
        self.assertEqual(bad_res.status_code, 200)
        self.assertIn("Full name is required.", bad_txt)
        self.assertIn("Please enter a valid email address.", bad_txt)
        self.assertIn("Password must be at least 8 characters long.", bad_txt)
        self.assertIn("Passwords do not match.", bad_txt)

        # Valid registration without optional academic fields works and redirects to /login
        reg_html2 = self.client.get("/register").get_data(as_text=True)
        ok_res = self.client.post(
            "/register",
            data={
                "csrf_token": self._extract_csrf(reg_html2),
                "full_name": "Jordan Lee",
                "email": "Dup@College.Example",
                "password": "Password123",
                "confirm_password": "Password123",
            },
            follow_redirects=False,
        )
        self.assertEqual(ok_res.status_code, 302)
        self.assertIn("/login", ok_res.location)

        saved = Student.query.filter_by(email="dup@college.example").first()
        self.assertIsNotNone(saved)
        self.assertNotEqual(saved.password_hash, "Password123")
        self.assertTrue(saved.check_password("Password123"))

        # Duplicate registration (case-insensitive) must be rejected
        reg_html3 = self.client.get("/register").get_data(as_text=True)
        dup_res = self.client.post(
            "/register",
            data={
                "csrf_token": self._extract_csrf(reg_html3),
                "full_name": "Another Student",
                "email": "dup@college.example",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertIn("An account with this email address already exists.", dup_res.get_data(as_text=True))

    def test_05_login_failure_rate_limit_and_logout(self) -> None:
        """Incorrect passwords fail, rate limiting triggers after 5 failures, and logout locks routes."""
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

        # Clear throttle map and verify real login + dashboard + logout
        _failed_login_attempts.clear()
        self._login_student("Rate@College.Example", "Password123")
        dash = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("Alex Rivera", dash)

        self.client.post("/logout", data={"csrf_token": self._extract_csrf(dash)}, follow_redirects=False)
        after_logout = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn("/login", after_logout.location)

    def test_06_profile_update_persists_and_locks_email(self) -> None:
        """Profile updates save to PostgreSQL and keep email locked."""
        self._register_and_login("profile@college.example")

        prof_html = self.client.get("/profile").get_data(as_text=True)
        self.assertIn("Alex Rivera", prof_html)

        update_res = self.client.post(
            "/profile/update",
            data={
                "csrf_token": self._extract_csrf(prof_html),
                "full_name": "Alex Rivera Updated",
                "email": "attacker@evil.example",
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

        db_student = Student.query.filter_by(email="profile@college.example").first()
        self.assertEqual(db_student.full_name, "Alex Rivera Updated")
        self.assertEqual(db_student.college_name, "Cyber Academy University")

    def test_07_lessons_quiz_challenge_report_and_logout_workflow(self) -> None:
        """Complete end-to-end student workflow across lessons, quiz, challenge, report, and logout."""
        self._register_and_login("fullflow@college.example")
        student = Student.query.filter_by(email="fullflow@college.example").first()

        dash_html = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("No activity recorded yet.", dash_html)

        lesson = Lesson.query.order_by(Lesson.id.asc()).first()
        lesson_html = self.client.get(f"/lesson/{lesson.id}").get_data(as_text=True)
        self.assertIn("Why This Topic Matters", lesson_html)

        self.client.post(
            f"/lesson/{lesson.id}/complete",
            data={"csrf_token": self._extract_csrf(lesson_html)},
            follow_redirects=True,
        )
        self.client.post(
            f"/lesson/{lesson.id}/complete",
            data={"csrf_token": self._extract_csrf(lesson_html)},
            follow_redirects=True,
        )
        self.assertEqual(
            StudentProgress.query.filter_by(student_id=student.id, lesson_id=lesson.id).count(),
            1,
        )

        quiz_html = self.client.get(f"/quiz/{lesson.id}").get_data(as_text=True)
        self.assertNotIn(lesson.questions[0].explanation, quiz_html)

        quiz_payload = {"csrf_token": self._extract_csrf(quiz_html)}
        for q in lesson.questions:
            quiz_payload[f"q_{q.id}"] = q.correct_answer

        quiz_res = self.client.post(f"/quiz/{lesson.id}/submit", data=quiz_payload)
        self.assertEqual(quiz_res.status_code, 200)
        self.assertIn("Final Score:", quiz_res.get_data(as_text=True))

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

        report_html = self.client.get("/report").get_data(as_text=True)
        self.assertIn("CYBER RISK LEARNING SCORE", report_html)
        self.assertIn("educational progress indicator", report_html.lower())
        self.assertIn("100.0%", report_html)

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

    def test_09_case_insensitive_login_and_unregistered_email_rejected(self) -> None:
        """Registered students log in regardless of email casing; unregistered emails always fail."""
        self._register_student("Mixed.Case@College.Example", password="Password123")

        # Unregistered email must be rejected
        login_html = self.client.get("/login").get_data(as_text=True)
        unknown_res = self.client.post(
            "/login",
            data={
                "csrf_token": self._extract_csrf(login_html),
                "email": "unregistered@college.example",
                "password": "Password123",
            },
        )
        self.assertEqual(unknown_res.status_code, 200)
        self.assertIn("Invalid email or password.", unknown_res.get_data(as_text=True))

        # Login with lowercase / uppercase variants succeeds
        self._login_student("mixed.case@college.example", password="Password123")

    def test_10_forgot_password_and_reset_password_flow(self) -> None:
        """PasswordResetToken stores SHA-256 hash, resets password once, and old password stops working."""
        self._register_student("resetme@college.example", password="OldPassword1")
        student = Student.query.filter_by(email="resetme@college.example").first()

        fp_html = self.client.get("/forgot-password").get_data(as_text=True)
        fp_res = self.client.post(
            "/forgot-password",
            data={"csrf_token": self._extract_csrf(fp_html), "email": "resetme@college.example"},
        )
        self.assertEqual(fp_res.status_code, 200)
        self.assertEqual(PasswordResetToken.query.filter_by(student_id=student.id).count(), 1)

        # Issue a known raw token to exercise GET + POST /reset-password
        token_rec, raw_token = PasswordResetToken.create_for_student(student.id)
        db.session.add(token_rec)
        db.session.commit()
        self.assertNotEqual(token_rec.token_hash, raw_token)

        rp_get = self.client.get(f"/reset-password?token={raw_token}")
        self.assertEqual(rp_get.status_code, 200)
        rp_html = rp_get.get_data(as_text=True)
        rp_post = self.client.post(
            "/reset-password",
            data={
                "csrf_token": self._extract_csrf(rp_html),
                "token": raw_token,
                "password": "NewPassword99",
                "confirm_password": "NewPassword99",
            },
            follow_redirects=False,
        )
        self.assertEqual(rp_post.status_code, 302)
        self.assertIn("/login", rp_post.location)

        # Old password fails; new password succeeds
        login_html = self.client.get("/login").get_data(as_text=True)
        old_try = self.client.post(
            "/login",
            data={
                "csrf_token": self._extract_csrf(login_html),
                "email": "resetme@college.example",
                "password": "OldPassword1",
            },
        )
        self.assertIn("Invalid email or password.", old_try.get_data(as_text=True))

        self._login_student("resetme@college.example", password="NewPassword99")

    def test_11_session_isolates_student_profiles(self) -> None:
        """Each logged-in student only sees and updates their own profile record."""
        self._register_student("alice@college.example", "Password123", full_name="Alice One")
        self._register_student("bob@college.example", "Password123", full_name="Bob Two")

        self._login_student("alice@college.example", "Password123")
        alice_prof = self.client.get("/profile").get_data(as_text=True)
        self.assertIn("Alice One", alice_prof)
        self.assertNotIn("Bob Two", alice_prof)

        self.client.post("/logout", data={"csrf_token": self._extract_csrf(alice_prof)})
        self._login_student("bob@college.example", "Password123")
        bob_prof = self.client.get("/profile").get_data(as_text=True)
        self.assertIn("Bob Two", bob_prof)
        self.assertNotIn("Alice One", bob_prof)

    def test_12_unconfigured_database_fails_closed(self) -> None:
        """When PostgreSQL database is unconfigured, login fails closed with clear message."""
        with patch("app.is_database_ready", return_value=False):
            login_html = self.client.get("/login").get_data(as_text=True)
            res = self.client.post(
                "/login",
                data={
                    "csrf_token": self._extract_csrf(login_html),
                    "email": "student@college.example",
                    "password": "Password123",
                },
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn("PostgreSQL database is not configured yet", res.get_data(as_text=True))

    def test_13_cybersecurity_domain_seeding_and_routes(self) -> None:
        """All 10 Cybersecurity modules, 80 lessons & 500 questions seed idempotently and routes resolve."""
        m_add, l_add, q_add = seed_cybersecurity_domain()
        self.assertEqual(m_add, 10)
        self.assertEqual(l_add, 80)
        self.assertEqual(q_add, 500)
        self.assertEqual(seed_cybersecurity_domain(), (0, 0, 0))

        for pub in (
            "/skills/cybersecurity",
            "/skills/cybersecurity/path/beginner",
            "/skills/cybersecurity/path/intermediate",
            "/skills/cybersecurity/path/advanced",
            "/skills/cybersecurity/modules",
            "/skills/cybersecurity/module/1",
            "/skills/cybersecurity/practice",
        ):
            self.assertEqual(self.client.get(pub).status_code, 200)

        for priv in (
            "/skills/cybersecurity/lesson/what-is-cybersecurity",
            "/skills/cybersecurity/quizzes",
            "/skills/cybersecurity/achievements",
            "/skills/cybersecurity/progress",
        ):
            res = self.client.get(priv, follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn("/login", res.location)

    def test_14_sequential_unlock_completion_xp_and_logout_persistence(self) -> None:
        """Lesson 2 stays locked until Lesson 1 completes; XP, badges & progress survive logout/login."""
        seed_cybersecurity_domain()
        self._register_and_login("cyberpath@college.example")

        # Lesson 2 must redirect cleanly until Lesson 1 is completed
        l2_blocked = self.client.get("/skills/cybersecurity/lesson/why-is-cybersecurity-important", follow_redirects=False)
        self.assertEqual(l2_blocked.status_code, 302)
        self.assertIn("what-is-cybersecurity", l2_blocked.location)

        l1_html = self.client.get("/skills/cybersecurity/lesson/what-is-cybersecurity").get_data(as_text=True)
        self.assertIn("Understanding What is Cybersecurity?", l1_html)
        comp = self.client.post(
            "/skills/cybersecurity/lesson/what-is-cybersecurity/complete",
            data={"csrf_token": self._extract_csrf(l1_html)},
            follow_redirects=True,
        )
        self.assertIn("Completed", comp.get_data(as_text=True))

        # Lesson 2 is now unlocked!
        l2_ok = self.client.get("/skills/cybersecurity/lesson/why-is-cybersecurity-important")
        self.assertEqual(l2_ok.status_code, 200)

        # Verify logout + login preserves saved progress & XP
        self.client.post("/logout", data={"csrf_token": self._extract_csrf(l2_ok.get_data(as_text=True))})
        self._login_student("cyberpath@college.example")
        prog_html = self.client.get("/skills/cybersecurity/progress").get_data(as_text=True)
        self.assertIn("25 XP", prog_html)
        self.assertIn("1 of 80 lessons", prog_html)

    def test_15_multiformat_lesson_quiz_and_module_assessment(self) -> None:
        """MCQ, True/False, Fill-Blank, Match & Scenario quizzes grade strictly with 70% pass score."""
        seed_cybersecurity_domain()
        self._register_and_login("quizpro@college.example")
        student = Student.query.filter_by(email="quizpro@college.example").first()

        quiz_url = "/skills/cybersecurity/quiz/lesson/what-is-cybersecurity"
        q_html = self.client.get(quiz_url).get_data(as_text=True)
        questions = CyberQuizQuestion.query.filter(
            CyberQuizQuestion.lesson_id == CyberLesson.query.filter_by(slug="what-is-cybersecurity").first().id,
            CyberQuizQuestion.scope == "lesson",
        ).all()
        self.assertEqual(len(questions), 5)
        self.assertNotIn(questions[0].explanation, q_html)

        payload = {"csrf_token": self._extract_csrf(q_html)}
        for q in questions:
            ans = q.get_correct_answer()
            if q.question_type == "match":
                for idx, left_k in enumerate(q.get_options().get("left", [])):
                    payload[f"q_{q.id}_m_{idx}"] = ans[left_k]
            else:
                payload[f"q_{q.id}"] = ans

        submit_res = self.client.post(quiz_url, data=payload)
        self.assertEqual(submit_res.status_code, 200)
        txt = submit_res.get_data(as_text=True)
        self.assertIn("5 / 5", txt)
        self.assertIn("100.0%", txt)
        self.assertIn("PASSED", txt)

        # Also test Module 1 10-question assessment
        mod_quiz_url = "/skills/cybersecurity/quiz/module/1"
        mq_html = self.client.get(mod_quiz_url).get_data(as_text=True)
        m1 = CyberModule.query.filter_by(module_number=1).first()
        m_qs = CyberQuizQuestion.query.filter_by(module_id=m1.id, scope="module").all()
        self.assertEqual(len(m_qs), 10)
        mpayload = {"csrf_token": self._extract_csrf(mq_html)}
        for q in m_qs:
            ans = q.get_correct_answer()
            if q.question_type == "match":
                for idx, left_k in enumerate(q.get_options().get("left", [])):
                    mpayload[f"q_{q.id}_m_{idx}"] = ans[left_k]
            else:
                mpayload[f"q_{q.id}"] = ans
        m_res = self.client.post(mod_quiz_url, data=mpayload)
        self.assertIn("10 / 10", m_res.get_data(as_text=True))
        self.assertEqual(CyberQuizAttempt.query.filter_by(student_id=student.id, passed=True).count(), 2)

    def test_16_practice_xp_badges_and_certificate_unlock(self) -> None:
        """Practice labs award XP/Phishing Detective badge and Beginner Certificate unlocks on 100% completion."""
        seed_cybersecurity_domain()
        self._register_and_login("champ@college.example")
        student = Student.query.filter_by(email="champ@college.example").first()

        # Certificate locked initially
        cert_locked = self.client.get("/skills/cybersecurity/certificate/beginner", follow_redirects=False)
        self.assertEqual(cert_locked.status_code, 302)

        # Practice activity awards XP & Phishing Detective badge
        pz_html = self.client.get("/skills/cybersecurity/practice").get_data(as_text=True)
        self.client.post(
            "/skills/cybersecurity/practice/record",
            data={"csrf_token": self._extract_csrf(pz_html), "activity_name": "Phishing Detective", "passed": "true"},
            follow_redirects=True,
        )
        self.assertIsNotNone(CyberUserBadge.query.filter_by(student_id=student.id, badge_slug="phishing-detective").first())

        # Complete all 30 Beginner lessons (Modules 1-4) and verify certificate unlocks
        beginner_mods = CyberModule.query.filter(CyberModule.module_number.in_([1, 2, 3, 4])).all()
        for bm in beginner_mods:
            for lesson in bm.lessons:
                l_page = self.client.get(f"/skills/cybersecurity/lesson/{lesson.slug}").get_data(as_text=True)
                self.client.post(
                    f"/skills/cybersecurity/lesson/{lesson.slug}/complete",
                    data={"csrf_token": self._extract_csrf(l_page)},
                )

        cert_ok = self.client.get("/skills/cybersecurity/certificate/beginner")
        self.assertEqual(cert_ok.status_code, 200)
        self.assertIn("Certificate of Completion", cert_ok.get_data(as_text=True))
        self.assertIsNotNone(CyberUserBadge.query.filter_by(student_id=student.id, badge_slug="cybersecurity-champion").first())

    def _create_and_login_admin(
        self,
        email: str = "admin@cyberlearn.example",
        password: str = "AdminSecure123!",
        full_name: str = "CyberLearn Admin",
    ) -> Admin:
        admin = Admin(full_name=full_name, email=email.lower(), role="super_admin", is_active=True)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()

        login_html = self.client.get("/admin/login").get_data(as_text=True)
        res = self.client.post(
            "/admin/login",
            data={
                "csrf_token": self._extract_csrf(login_html),
                "email": email,
                "password": password,
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        self.assertIn("/admin/dashboard", res.location)
        return admin

    def test_17_admin_rbac_blocks_unauthenticated_and_students(self) -> None:
        """Unauthenticated visitors redirect to /admin/login; logged-in students receive 403 on all /admin/* routes."""
        admin_routes = (
            "/admin/dashboard",
            "/admin/students",
            "/admin/courses",
            "/admin/lessons",
            "/admin/quizzes",
            "/admin/awareness-lab",
            "/admin/reports",
            "/admin/settings",
        )
        for route in admin_routes:
            res = self.client.get(route, follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn("/admin/login", res.location)

        # Public admin registration must NOT exist
        self.assertEqual(self.client.get("/admin/register").status_code, 404)

        # Logged-in student must receive 403 Access Denied across every admin page
        self._register_and_login("student_blocked@college.example")
        for route in admin_routes:
            res = self.client.get(route, follow_redirects=False)
            self.assertEqual(res.status_code, 403, f"Student should be blocked with 403 on {route}")

        # Before any admin exists, /admin/login shows clear setup guidance
        self.client.post(
            "/logout",
            data={"csrf_token": self._extract_csrf(self.client.get("/dashboard").get_data(as_text=True))},
        )
        adm_html = self.client.get("/admin/login").get_data(as_text=True)
        no_adm = self.client.post(
            "/admin/login",
            data={
                "csrf_token": self._extract_csrf(adm_html),
                "email": "student_blocked@college.example",
                "password": "Password123",
            },
        )
        self.assertEqual(no_adm.status_code, 200)
        self.assertIn("No administrator account exists yet.", no_adm.get_data(as_text=True))

        # Once an admin exists, student credentials must fail with Invalid administrator credentials
        real_adm = Admin(full_name="Root Admin", email="root@cyberlearn.example", role="super_admin", is_active=True)
        real_adm.set_password("RootAdminPass123!")
        db.session.add(real_adm)
        db.session.commit()

        adm_html2 = self.client.get("/admin/login").get_data(as_text=True)
        bad_admin = self.client.post(
            "/admin/login",
            data={
                "csrf_token": self._extract_csrf(adm_html2),
                "email": "student_blocked@college.example",
                "password": "Password123",
            },
        )
        self.assertEqual(bad_admin.status_code, 200)
        self.assertIn("Invalid administrator credentials.", bad_admin.get_data(as_text=True))

    def test_18_admin_dashboard_shows_real_postgresql_stats(self) -> None:
        """Admin dashboard aggregates real DB student, course, lesson, quiz & average score numbers."""
        self._register_student("alpha@college.example", full_name="Alpha Student")
        self._register_student("beta@college.example", full_name="Beta Student")
        alpha = Student.query.filter_by(email="alpha@college.example").first()
        db.session.add(
            QuizAttempt(
                student_id=alpha.id,
                lesson_id=1,
                topic="Cybersecurity Basics",
                score=2,
                total_questions=3,
                percentage=66.7,
            )
        )
        db.session.commit()

        self._create_and_login_admin()
        dash = self.client.get("/admin/dashboard")
        self.assertEqual(dash.status_code, 200)
        html = dash.get_data(as_text=True)
        self.assertIn("Alpha Student", html)
        self.assertIn("Beta Student", html)
        self.assertIn("66.7%", html)
        self.assertIn("4", html)  # 4 seeded courses

    def test_19_admin_student_search_toggle_status_and_delete(self) -> None:
        """Admin searches students, toggles active/inactive (blocking login), and deletes with confirmation."""
        self._register_student("manage_me@college.example", "Password123", full_name="Target Student")
        st = Student.query.filter_by(email="manage_me@college.example").first()
        self._create_and_login_admin()

        search_html = self.client.get("/admin/students?q=Target").get_data(as_text=True)
        self.assertIn("manage_me@college.example", search_html)
        self.assertNotIn(st.password_hash, search_html)

        detail_html = self.client.get(f"/admin/students/{st.id}").get_data(as_text=True)
        self.assertIn("Target Student", detail_html)

        # Deactivate student
        csrf = self._extract_csrf(search_html)
        self.client.post(f"/admin/students/{st.id}/toggle-status", data={"csrf_token": csrf}, follow_redirects=True)
        self.assertFalse(db.session.get(Student, st.id).is_active)

        # Verify deactivated student cannot log in
        self.client.post("/admin/logout", data={"csrf_token": csrf})
        s_login = self.client.get("/login").get_data(as_text=True)
        deact_try = self.client.post(
            "/login",
            data={
                "csrf_token": self._extract_csrf(s_login),
                "email": "manage_me@college.example",
                "password": "Password123",
            },
        )
        self.assertIn("deactivated by an administrator", deact_try.get_data(as_text=True))

        # Re-login admin and delete student with explicit confirmation
        adm_html = self.client.get("/admin/login").get_data(as_text=True)
        self.client.post(
            "/admin/login",
            data={"csrf_token": self._extract_csrf(adm_html), "email": "admin@cyberlearn.example", "password": "AdminSecure123!"},
        )
        list_html = self.client.get("/admin/students").get_data(as_text=True)
        self.client.post(
            f"/admin/students/{st.id}/delete",
            data={"csrf_token": self._extract_csrf(list_html), "confirm_delete": "yes"},
            follow_redirects=True,
        )
        self.assertIsNone(db.session.get(Student, st.id))

    def test_20_admin_course_and_lesson_crud_preview_and_publish(self) -> None:
        """Admin creates/edits courses & lessons, previews draft lessons, and unpublished lessons stay hidden from students."""
        self._create_and_login_admin()

        courses_html = self.client.get("/admin/courses").get_data(as_text=True)
        self.client.post(
            "/admin/courses/create",
            data={
                "csrf_token": self._extract_csrf(courses_html),
                "title": "Zero Trust Architecture",
                "category": "Network & Privacy",
                "level": "Intermediate",
                "description": "Deep dive into Zero Trust principles for modern student labs.",
                "thumbnail_url": "/static/images/hero-edtech-platform.svg",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        course = Course.query.filter_by(title="Zero Trust Architecture").first()
        self.assertIsNotNone(course)

        # Edit course
        edit_html = self.client.get(f"/admin/courses/{course.id}/edit").get_data(as_text=True)
        self.client.post(
            f"/admin/courses/{course.id}/edit",
            data={
                "csrf_token": self._extract_csrf(edit_html),
                "title": "Zero Trust Architecture v2",
                "category": "Network & Privacy",
                "level": "Intermediate",
                "description": "Updated Zero Trust architecture fundamentals.",
                "thumbnail_url": "/static/images/hero-edtech-platform.svg",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        self.assertEqual(db.session.get(Course, course.id).title, "Zero Trust Architecture v2")

        # Create unpublished lesson, preview it, and confirm student cannot see it until published
        lf_html = self.client.get("/admin/lessons/create").get_data(as_text=True)
        self.client.post(
            "/admin/lessons/create",
            data={
                "csrf_token": self._extract_csrf(lf_html),
                "title": "Microsegmentation Draft",
                "topic": "Zero Trust",
                "course_id": str(course.id),
                "difficulty": "Intermediate",
                "estimated_minutes": "20",
                "description": "Isolating workloads inside campus clouds.",
                "introduction": "Intro to microsegmentation.",
                "explanation": "Limit lateral movement using least-privilege segments.",
                "safety_tips": "Enforce MFA on internal consoles",
                "key_points": "Verify explicitly",
            },
            follow_redirects=True,
        )
        draft_lesson = Lesson.query.filter_by(title="Microsegmentation Draft").first()
        self.assertIsNotNone(draft_lesson)
        self.assertFalse(draft_lesson.is_published)

        prev_res = self.client.get(f"/admin/lessons/{draft_lesson.id}/preview")
        self.assertEqual(prev_res.status_code, 200)
        self.assertIn("Microsegmentation Draft", prev_res.get_data(as_text=True))

        # Logout admin, login student -> draft lesson hidden
        self.client.post("/admin/logout", data={"csrf_token": self._extract_csrf(prev_res.get_data(as_text=True))})
        self._register_and_login("draftcheck@college.example")
        s_lessons = self.client.get("/lessons").get_data(as_text=True)
        self.assertNotIn("Microsegmentation Draft", s_lessons)

    def test_21_admin_quiz_creation_mcq_management_and_student_results(self) -> None:
        """Admin creates a quiz & MCQs, student takes it (no exposed answers), and Admin sees the score."""
        self._create_and_login_admin()

        qlist_html = self.client.get("/admin/quizzes").get_data(as_text=True)
        self.client.post(
            "/admin/quizzes/create",
            data={
                "csrf_token": self._extract_csrf(qlist_html),
                "title": "Admin Cloud Defense Check",
                "topic": "Cloud Defense",
                "instructions": "Select the best cloud security choice.",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        qz = Quiz.query.filter_by(title="Admin Cloud Defense Check").first()
        self.assertIsNotNone(qz)

        qd_html = self.client.get(f"/admin/quizzes/{qz.id}").get_data(as_text=True)
        self.client.post(
            f"/admin/quizzes/{qz.id}/questions/add",
            data={
                "csrf_token": self._extract_csrf(qd_html),
                "question": "Which principle limits each user to only the permissions needed?",
                "option_a": "Least Privilege",
                "option_b": "Open Access",
                "option_c": "Default Credentials",
                "option_d": "Plaintext Logs",
                "correct_answer": "A",
                "explanation": "Least privilege minimizes blast radius if an account is compromised.",
            },
            follow_redirects=True,
        )
        added_q = QuizQuestion.query.filter_by(quiz_id=qz.id).first()
        self.assertIsNotNone(added_q)

        # Switch to student to take custom quiz without seeing correct answer upfront
        self.client.post("/admin/logout", data={"csrf_token": self._extract_csrf(qd_html)})
        self._register_and_login("quiztaker@college.example", full_name="Quiz Taker")

        arena_html = self.client.get("/quiz").get_data(as_text=True)
        self.assertIn("Admin Cloud Defense Check", arena_html)

        take_html = self.client.get(f"/quiz/custom/{qz.id}").get_data(as_text=True)
        self.assertNotIn(added_q.explanation, take_html)
        res = self.client.post(
            f"/quiz/custom/{qz.id}",
            data={"csrf_token": self._extract_csrf(take_html), f"q_{added_q.id}": "A"},
        )
        self.assertIn("1 / 1", res.get_data(as_text=True))

        # Verify Admin sees the student's quiz result
        self.client.post("/logout", data={"csrf_token": self._extract_csrf(res.get_data(as_text=True))})
        adm_login = self.client.get("/admin/login").get_data(as_text=True)
        self.client.post(
            "/admin/login",
            data={"csrf_token": self._extract_csrf(adm_login), "email": "admin@cyberlearn.example", "password": "AdminSecure123!"},
        )
        qz_results_html = self.client.get(f"/admin/quizzes/{qz.id}").get_data(as_text=True)
        self.assertIn("Quiz Taker", qz_results_html)
        self.assertIn("100.0%", qz_results_html)

    def test_22_admin_awareness_lab_reports_settings_and_logout(self) -> None:
        """Admin manages Awareness Lab cases, views/exports Reports, updates Settings, and logs out cleanly."""
        self._register_student("reporter@college.example", full_name="Report Student")
        rep_st = Student.query.filter_by(email="reporter@college.example").first()
        db.session.add(StudentProgress(student_id=rep_st.id, lesson_id=1, completion_status="completed"))
        db.session.commit()

        self._create_and_login_admin()

        # Awareness Lab CRUD
        aw_html = self.client.get("/admin/awareness-lab").get_data(as_text=True)
        self.client.post(
            "/admin/awareness-lab/create",
            data={
                "csrf_token": self._extract_csrf(aw_html),
                "title": "Fictional Dorm Wi-Fi Alert",
                "activity_type": "phishing_example",
                "channel": "Email",
                "sender_label": "Dorm Net <wifi@dorm-auth-check.example>",
                "subject_line": "Router Re-auth Needed",
                "message_body": "Confirm your portal password on http://dorm-auth-check.example/login",
                "expected_verdict": "suspicious",
                "warning_signs": "Unofficial .example domain\nPassword request",
                "explanation": "Legitimate campus IT never requests passwords via random email links.",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        self.assertIsNotNone(AwarenessActivity.query.filter_by(title="Fictional Dorm Wi-Fi Alert").first())

        # Reports & CSV Export
        rep_html = self.client.get("/admin/reports?q=Report").get_data(as_text=True)
        self.assertIn("Report Student", rep_html)
        self.assertIn("Introduction to Cybersecurity", rep_html)
        csv_res = self.client.get("/admin/reports/export")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("Report Student", csv_res.get_data(as_text=True))

        # Settings (profile + website + password change)
        set_html = self.client.get("/admin/settings").get_data(as_text=True)
        csrf = self._extract_csrf(set_html)
        self.client.post(
            "/admin/settings",
            data={
                "csrf_token": csrf,
                "action": "website",
                "site_name": "CYBERLEARN PRO",
                "tagline": "Learn Smart. Stay Safe. Be Cyber Aware.",
                "support_email": "security@cyberlearn.example",
                "announcement_banner": "Spring Lab Open",
            },
            follow_redirects=True,
        )
        self.assertEqual(PlatformSetting.query.first().site_name, "CYBERLEARN PRO")

        set_html2 = self.client.get("/admin/settings").get_data(as_text=True)
        self.client.post(
            "/admin/settings",
            data={
                "csrf_token": self._extract_csrf(set_html2),
                "action": "password",
                "current_password": "AdminSecure123!",
                "new_password": "AdminNewPass456!",
                "confirm_password": "AdminNewPass456!",
            },
            follow_redirects=True,
        )

        # Logout and verify admin routes lock again + new password works
        logout_res = self.client.post(
            "/admin/logout",
            data={"csrf_token": self._extract_csrf(set_html2)},
            follow_redirects=False,
        )
        self.assertEqual(logout_res.status_code, 302)
        self.assertEqual(self.client.get("/admin/dashboard", follow_redirects=False).status_code, 302)

        adm_relogin = self.client.get("/admin/login").get_data(as_text=True)
        ok_res = self.client.post(
            "/admin/login",
            data={
                "csrf_token": self._extract_csrf(adm_relogin),
                "email": "admin@cyberlearn.example",
                "password": "AdminNewPass456!",
            },
            follow_redirects=False,
        )
        self.assertEqual(ok_res.status_code, 302)
        self.assertIn("/admin/dashboard", ok_res.location)

    def test_23_courses_category_urls_and_study_materials_student_flow(self) -> None:
        """All 8 lessons link to 4 courses, homepage category URLs filter real lessons, and student /courses + /study-materials work."""
        all_lessons = Lesson.query.order_by(Lesson.id.asc()).all()
        self.assertEqual(len(all_lessons), 8)
        for lesson in all_lessons:
            self.assertIsNotNone(lesson.course_id, f"Lesson {lesson.title} is missing course_id")

        self.assertEqual(Course.query.count(), 4)
        self.assertEqual(StudyMaterial.query.count(), 4)

        # Homepage category URLs must resolve to non-empty lessons
        home_html = self.client.get("/").get_data(as_text=True)
        cat_topics = re.findall(r'/lessons\?topic=([^"&]+)', home_html)
        self.assertEqual(len(cat_topics), 4)

        self._register_and_login("coursetester@college.example", full_name="Course Tester")

        from urllib.parse import unquote_plus

        for raw_topic in cat_topics:
            res = self.client.get(f"/lessons?topic={raw_topic}")
            self.assertEqual(res.status_code, 200)
            self.assertNotIn("No lessons found matching your filter", res.get_data(as_text=True), f"Broken category link: {unquote_plus(raw_topic)}")

        # Student /courses page displays courses & progress
        courses_res = self.client.get("/courses")
        self.assertEqual(courses_res.status_code, 200)
        c_html = courses_res.get_data(as_text=True)
        self.assertIn("Cybersecurity Foundations", c_html)
        self.assertIn("Account &amp; Password Security", c_html)

        # Completing lesson updates course progress on /courses & /dashboard
        l1_html = self.client.get("/lesson/1").get_data(as_text=True)
        self.assertIn("CIA Triad &amp; Digital Hygiene Cheat Sheet", l1_html)
        self.client.post("/lesson/1/complete", data={"csrf_token": self._extract_csrf(l1_html)}, follow_redirects=True)
        c_after = self.client.get("/courses").get_data(as_text=True)
        self.assertIn("1 / 2 lessons done", c_after)

        # Student /study-materials list & download
        mat_res = self.client.get("/study-materials")
        self.assertEqual(mat_res.status_code, 200)
        self.assertIn("Phishing Red Flags", mat_res.get_data(as_text=True))
        dl_res = self.client.get("/study-materials/1/download")
        self.assertEqual(dl_res.status_code, 200)
        self.assertIn("CYBERLEARN", dl_res.get_data(as_text=True))

    def test_24_admin_study_materials_crud_and_rbac(self) -> None:
        """Admin creates, edits, toggles publish, and deletes Study Materials; students cannot access /admin/materials."""
        self._register_and_login("mat_student@college.example")
        self.assertEqual(self.client.get("/admin/materials").status_code, 403)
        self.client.post("/logout", data={"csrf_token": self._extract_csrf(self.client.get("/dashboard").get_data(as_text=True))})

        self._create_and_login_admin()
        mat_page = self.client.get("/admin/materials").get_data(as_text=True)
        self.assertIn("CIA Triad", mat_page)

        self.client.post(
            "/admin/materials/create",
            data={
                "csrf_token": self._extract_csrf(mat_page),
                "title": "Firewall Rules Summary",
                "material_type": "Cheat Sheet",
                "course_id": "4",
                "description": "Quick summary of ingress vs egress firewall rules.",
                "content_text": "Block unused inbound ports by default.",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        mat = StudyMaterial.query.filter_by(title="Firewall Rules Summary").first()
        self.assertIsNotNone(mat)

        edit_page = self.client.get(f"/admin/materials/{mat.id}/edit").get_data(as_text=True)
        self.client.post(
            f"/admin/materials/{mat.id}/edit",
            data={
                "csrf_token": self._extract_csrf(edit_page),
                "title": "Firewall Rules Summary v2",
                "material_type": "Reference",
                "course_id": "4",
                "description": "Updated ingress vs egress summary.",
                "content_text": "Deny-by-default firewall baseline.",
                "resource_url": "",
                "is_published": "1",
            },
            follow_redirects=True,
        )
        self.assertEqual(db.session.get(StudyMaterial, mat.id).title, "Firewall Rules Summary v2")

        list_after = self.client.get("/admin/materials").get_data(as_text=True)
        self.client.post(
            f"/admin/materials/{mat.id}/delete",
            data={"csrf_token": self._extract_csrf(list_after), "confirm_delete": "yes"},
            follow_redirects=True,
        )
        self.assertIsNone(db.session.get(StudyMaterial, mat.id))

    def test_25_admin_student_management_analytics_filters_pagination_and_details(self) -> None:
        """Admin Student Management shows live KPIs, search, date/status filters, sort, pagination, details, and analytics."""
        from datetime import datetime, timezone

        # Register 11 students + 1 older student to test pagination, sort & date filter
        for idx in range(11):
            self._register_student(f"student{idx}@college.example", full_name=f"Student {idx:02d}")
        self._register_student("legacy@college.example", full_name="Legacy Learner")
        legacy = Student.query.filter_by(email="legacy@college.example").first()
        legacy.created_at = datetime(2025, 1, 15, 10, 30, tzinfo=timezone.utc)
        db.session.add(StudentProgress(student_id=legacy.id, lesson_id=1, completion_status="completed"))
        db.session.add(
            QuizAttempt(
                student_id=legacy.id,
                lesson_id=1,
                topic="Cybersecurity Basics",
                score=3,
                total_questions=3,
                percentage=100.0,
            )
        )
        db.session.commit()

        self._create_and_login_admin()

        # Page 1 (newest first, 10 per page) vs Page 2
        p1 = self.client.get("/admin/students").get_data(as_text=True)
        self.assertIn("Registered Students (12)", p1)
        self.assertIn("Student 10", p1)
        self.assertIn("Page 1 of 2", p1)
        self.assertIn("Student Registrations by Day", p1)
        self.assertIn("Registrations by Month", p1)

        p2 = self.client.get("/admin/students?page=2").get_data(as_text=True)
        self.assertIn("Legacy Learner", p2)

        # Search by name, search by email, date filter, and oldest sort
        by_name = self.client.get("/admin/students?q=Legacy").get_data(as_text=True)
        self.assertIn("legacy@college.example", by_name)

        by_email = self.client.get("/admin/students?q=student5@college.example").get_data(as_text=True)
        self.assertIn("Student 05", by_email)

        by_date = self.client.get("/admin/students?reg_date=2025-01-15").get_data(as_text=True)
        self.assertIn("Registered Students (1)", by_date)
        self.assertIn("Legacy Learner", by_date)

        oldest_p1 = self.client.get("/admin/students?sort=oldest").get_data(as_text=True)
        self.assertIn("Legacy Learner", oldest_p1)

        # Student detail view shows enrolled courses, quiz scores, progress & recent activity
        detail_html = self.client.get(f"/admin/students/{legacy.id}").get_data(as_text=True)
        self.assertIn(f"#{legacy.id}", detail_html)
        self.assertIn("Cybersecurity Foundations", detail_html)
        self.assertIn("100.0%", detail_html)
        self.assertIn("Recent Learning Activity", detail_html)
        self.assertNotIn(legacy.password_hash, detail_html)

        # Deactivate preserves history & updates Inactive KPI; Reactivate restores Active
        csrf = self._extract_csrf(detail_html)
        self.client.post(f"/admin/students/{legacy.id}/toggle-status", data={"csrf_token": csrf}, follow_redirects=True)
        inactive_html = self.client.get("/admin/students?status=inactive").get_data(as_text=True)
        self.assertIn("Legacy Learner", inactive_html)
        self.assertEqual(QuizAttempt.query.filter_by(student_id=legacy.id).count(), 1)

        self.client.post(f"/admin/students/{legacy.id}/toggle-status", data={"csrf_token": self._extract_csrf(inactive_html)}, follow_redirects=True)
        self.assertTrue(db.session.get(Student, legacy.id).is_active)

    def test_26_beginner_study_materials_modules_detail_and_download(self) -> None:
        """All 18 Beginner Study Materials across 4 modules render, filter, open detail pages, and download."""
        self.assertEqual(BeginnerStudyMaterial.query.count(), 18)
        self.assertEqual(StudyMaterial.query.count(), 4)

        # Unauthenticated access redirects to login
        self.assertEqual(self.client.get("/study-materials/beginner/how-the-internet-works").status_code, 302)

        self._register_student("beginner.reader@college.example", full_name="Beginner Reader")
        self._login_student("beginner.reader@college.example")

        # Main Study Materials page renders all 4 beginner modules + existing guides
        page = self.client.get("/study-materials").get_data(as_text=True)
        self.assertIn("Computer &amp; Internet Fundamentals", page)
        self.assertIn("Networking Basics", page)
        self.assertIn("How the Internet Works", page)
        self.assertIn("MAC Address", page)
        self.assertIn("CIA Triad &amp; Digital Hygiene Cheat Sheet", page)

        # Filter by module 4 and search query
        mod4_page = self.client.get("/study-materials?module=4").get_data(as_text=True)
        self.assertIn("LAN, WAN and MAN", mod4_page)
        self.assertNotIn("How the Internet Works", mod4_page)

        # Detail page + Prev/Next + download
        detail_res = self.client.get("/study-materials/beginner/what-is-dns")
        self.assertEqual(detail_res.status_code, 200)
        detail_html = detail_res.get_data(as_text=True)
        self.assertIn("What is DNS?", detail_html)
        self.assertIn("Real-World Analogy", detail_html)
        self.assertIn("Practical Safety Tip", detail_html)

        dns_item = BeginnerStudyMaterial.query.filter_by(slug="what-is-dns").first()
        dl_res = self.client.get(f"/study-materials/beginner/{dns_item.id}/download")
        self.assertEqual(dl_res.status_code, 200)
        self.assertIn("CYBERLEARN BEGINNER STUDY MATERIAL", dl_res.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
