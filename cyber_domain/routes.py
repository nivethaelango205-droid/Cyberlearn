"""
CyberLearn Cybersecurity Learning Domain Blueprint (`/skills/cybersecurity/...`)
-------------------------------------------------------------------------------
Implements:
- Overview & Cybersecurity Learning Dashboard
- Beginner, Intermediate & Advanced Learning Paths
- 10 Modules & 80 Structured Lessons with Sequential Unlocking
- Multi-Format Lesson Quizzes (5+ Qs) & Module Assessments (10+ Qs)
- 6 Safe Educational Practice Zone Activities
- Gamification: XP, Daily Streaks, Achievement Badges, Leaderboard & Certificates
"""

from __future__ import annotations

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required

from cyber_domain.practice_data import (
    BADGE_CATALOG,
    LEARNING_PATHS,
    PRACTICE_NETWORK_CHALLENGES,
    PRACTICE_PHISHING_CASES,
    PRACTICE_SCENARIO_CHALLENGES,
    SECURE_OR_INSECURE_ITEMS,
)
from cyber_domain.service import (
    build_cybersecurity_metrics,
    ensure_cyber_seeded,
    grade_cyber_quiz,
    is_lesson_unlocked,
    mark_cyber_lesson_completed,
    record_practice_activity_xp,
    serialize_safe_questions,
)
from models import CyberLesson, CyberModule, CyberQuizQuestion


cyber_bp = Blueprint("cyber", __name__, url_prefix="/skills/cybersecurity")


def _sb_tokens() -> tuple[str, str]:
    return (
        session.get("supabase_user_id", ""),
        session.get("supabase_access_token", ""),
    )


def _current_student_id() -> int | None:
    if current_user.is_authenticated and not getattr(current_user, "is_admin_account", False):
        return current_user.id
    return None


@cyber_bp.before_request
def _redirect_admin_from_student_actions():
    """Keep admin accounts separated from student-only interactive domain endpoints."""
    student_only_endpoints = {
        "cyber.lesson_detail",
        "cyber.complete_lesson",
        "cyber.take_lesson_quiz",
        "cyber.take_module_assessment",
        "cyber.quizzes_hub",
        "cyber.record_practice",
        "cyber.achievements",
        "cyber.my_progress",
        "cyber.certificate",
    }
    if (
        request.endpoint in student_only_endpoints
        and current_user.is_authenticated
        and getattr(current_user, "is_admin_account", False)
    ):
        flash("Administrator accounts cannot submit student progress. Switched to Admin Dashboard.", "warning")
        return redirect(url_for("admin.dashboard"))
    return None


@cyber_bp.route("")
def overview():
    """Explore Skills -> Cybersecurity Overview & Student Dashboard."""
    metrics = build_cybersecurity_metrics(_current_student_id())
    return render_template(
        "cyber/overview.html",
        metrics=metrics,
        badge_catalog=BADGE_CATALOG,
    )


@cyber_bp.route("/path/<path_slug>")
def learning_path(path_slug: str):
    """Render Beginner, Intermediate, or Advanced Awareness Learning Path."""
    metrics = build_cybersecurity_metrics(_current_student_id())
    path_data = next((p for p in metrics["path_summaries"] if p["slug"] == path_slug), None)
    if path_data is None:
        flash("Learning path not found.", "warning")
        return redirect(url_for("cyber.overview"))
    return render_template("cyber/path_detail.html", path_data=path_data, metrics=metrics)


@cyber_bp.route("/modules")
def modules_list():
    """All 10 Cybersecurity Modules catalog with optional level filter."""
    metrics = build_cybersecurity_metrics(_current_student_id())
    path_filter = request.args.get("path", "").strip().lower()
    filtered = (
        [ms for ms in metrics["module_summaries"] if ms["module"].learning_path == path_filter]
        if path_filter in ("beginner", "intermediate", "advanced")
        else metrics["module_summaries"]
    )
    return render_template(
        "cyber/modules.html",
        modules_list=filtered,
        path_filter=path_filter,
        metrics=metrics,
    )


@cyber_bp.route("/module/<int:module_number>")
def module_detail(module_number: int):
    """Display one module, its lessons (with sequential lock states), and module assessment."""
    metrics = build_cybersecurity_metrics(_current_student_id())
    mod_summary = next(
        (ms for ms in metrics["module_summaries"] if ms["module"].module_number == module_number),
        None,
    )
    if mod_summary is None:
        flash("Cybersecurity module not found.", "warning")
        return redirect(url_for("cyber.modules_list"))

    module = mod_summary["module"]
    completed_ids = metrics["completed_ids"]
    lesson_rows = []
    for l in module.lessons:
        unlocked = is_lesson_unlocked(l, completed_ids)
        lesson_rows.append(
            {
                "lesson": l,
                "is_completed": l.id in completed_ids,
                "is_unlocked": unlocked if current_user.is_authenticated else (l.lesson_number == 1),
            }
        )

    assessment_count = CyberQuizQuestion.query.filter_by(module_id=module.id, scope="module").count()
    return render_template(
        "cyber/module_detail.html",
        mod_summary=mod_summary,
        module=module,
        lesson_rows=lesson_rows,
        assessment_count=assessment_count,
        metrics=metrics,
    )


@cyber_bp.route("/lesson/<slug>")
@login_required
def lesson_detail(slug: str):
    """Render the full 15-section interactive lesson workspace with embedded quiz & sequential lock."""
    ensure_cyber_seeded()
    lesson = CyberLesson.query.filter_by(slug=slug).first()
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("cyber.modules_list"))

    metrics = build_cybersecurity_metrics(current_user.id)
    completed_ids = metrics["completed_ids"]

    if not is_lesson_unlocked(lesson, completed_ids):
        prev_l = CyberLesson.query.filter_by(
            module_id=lesson.module_id,
            lesson_number=lesson.lesson_number - 1,
        ).first()
        flash(
            f"Complete Lesson {lesson.lesson_number - 1} first to unlock '{lesson.title}' sequentially.",
            "warning",
        )
        if prev_l:
            return redirect(url_for("cyber.lesson_detail", slug=prev_l.slug))
        return redirect(url_for("cyber.module_detail", module_number=lesson.module.module_number))

    module = lesson.module
    all_lessons = CyberLesson.query.order_by(CyberLesson.sort_order.asc()).all()
    idx = all_lessons.index(lesson)
    prev_lesson = all_lessons[idx - 1] if idx > 0 else None
    next_lesson = all_lessons[idx + 1] if idx + 1 < len(all_lessons) else None

    raw_questions = (
        CyberQuizQuestion.query.filter_by(lesson_id=lesson.id, scope="lesson")
        .order_by(CyberQuizQuestion.sort_order.asc())
        .all()
    )
    safe_questions = serialize_safe_questions(raw_questions, shuffle=True)

    return render_template(
        "cyber/lesson_detail.html",
        lesson=lesson,
        module=module,
        content=lesson.get_content(),
        is_completed=lesson.id in completed_ids,
        prev_lesson=prev_lesson,
        next_lesson=next_lesson,
        questions=safe_questions,
        completed_ids=completed_ids,
        metrics=metrics,
    )


@cyber_bp.route("/lesson/<slug>/complete", methods=["POST"])
@login_required
def complete_lesson(slug: str):
    """Mark lesson completed cleanly, unlock next lesson, and award XP & badges."""
    ensure_cyber_seeded()
    lesson = CyberLesson.query.filter_by(slug=slug).first()
    if lesson is None:
        flash("Lesson not found.", "warning")
        return redirect(url_for("cyber.modules_list"))

    sb_uid, token = _sb_tokens()
    newly_completed, new_badges = mark_cyber_lesson_completed(current_user.id, lesson, sb_uid, token)

    if newly_completed:
        flash(f"Completed '{lesson.title}'! +25 XP awarded and next lesson unlocked.", "success")
    else:
        flash(f"'{lesson.title}' is already completed.", "success")

    for badge in new_badges:
        flash(f"Badge Unlocked: {badge['title']} (+{badge['xp_reward']} XP)!", "success")

    return redirect(url_for("cyber.lesson_detail", slug=lesson.slug))


@cyber_bp.route("/quiz/lesson/<slug>", methods=["GET", "POST"])
@login_required
def take_lesson_quiz(slug: str):
    """5-question Knowledge Check for an individual lesson across multiple question types."""
    ensure_cyber_seeded()
    lesson = CyberLesson.query.filter_by(slug=slug).first()
    if lesson is None:
        flash("Quiz lesson not found.", "warning")
        return redirect(url_for("cyber.quizzes_hub"))

    raw_questions = (
        CyberQuizQuestion.query.filter_by(lesson_id=lesson.id, scope="lesson")
        .order_by(CyberQuizQuestion.sort_order.asc())
        .all()
    )
    result = None
    if request.method == "POST":
        sb_uid, token = _sb_tokens()
        result = grade_cyber_quiz(
            student_id=current_user.id,
            module=lesson.module,
            questions=raw_questions,
            form_data=request.form,
            scope="lesson",
            lesson=lesson,
            sb_uid=sb_uid,
            access_token=token,
        )
        flash(
            f"Lesson quiz submitted: {result['score']}/{result['total']} ({result['percentage']}%) — "
            f"{'PASSED!' if result['passed'] else 'Try again to pass (70%+).'}",
            "success" if result["passed"] else "warning",
        )
        for badge in result["new_badges"]:
            flash(f"Badge Unlocked: {badge['title']} (+{badge['xp_reward']} XP)!", "success")

    safe_questions = serialize_safe_questions(raw_questions, shuffle=True)
    return render_template(
        "cyber/quiz.html",
        quiz_title=f"{lesson.title} — Knowledge Check",
        quiz_subtitle=f"Module {lesson.module.module_number}: {lesson.module.title}",
        back_url=url_for("cyber.lesson_detail", slug=lesson.slug),
        back_label="Back to Lesson",
        submit_url=url_for("cyber.take_lesson_quiz", slug=lesson.slug),
        questions=safe_questions,
        result=result,
        lesson=lesson,
        module=lesson.module,
    )


@cyber_bp.route("/quiz/module/<int:module_number>", methods=["GET", "POST"])
@login_required
def take_module_assessment(module_number: int):
    """10-question Module Assessment covering all concepts across 5 interactive question types."""
    ensure_cyber_seeded()
    module = CyberModule.query.filter_by(module_number=module_number).first()
    if module is None:
        flash("Module assessment not found.", "warning")
        return redirect(url_for("cyber.quizzes_hub"))

    raw_questions = (
        CyberQuizQuestion.query.filter_by(module_id=module.id, scope="module")
        .order_by(CyberQuizQuestion.sort_order.asc())
        .all()
    )
    result = None
    if request.method == "POST":
        sb_uid, token = _sb_tokens()
        result = grade_cyber_quiz(
            student_id=current_user.id,
            module=module,
            questions=raw_questions,
            form_data=request.form,
            scope="module",
            lesson=None,
            sb_uid=sb_uid,
            access_token=token,
        )
        flash(
            f"Module {module.module_number} assessment: {result['score']}/{result['total']} ({result['percentage']}%) — "
            f"{'PASSED!' if result['passed'] else 'Needs 70% to pass.'}",
            "success" if result["passed"] else "warning",
        )
        for badge in result["new_badges"]:
            flash(f"Badge Unlocked: {badge['title']} (+{badge['xp_reward']} XP)!", "success")

    safe_questions = serialize_safe_questions(raw_questions, shuffle=True)
    return render_template(
        "cyber/quiz.html",
        quiz_title=f"Module {module.module_number} Assessment: {module.title}",
        quiz_subtitle=f"{len(safe_questions)} questions • 70% pass score • +75 XP reward",
        back_url=url_for("cyber.module_detail", module_number=module.module_number),
        back_label=f"Back to Module {module.module_number}",
        submit_url=url_for("cyber.take_module_assessment", module_number=module.module_number),
        questions=safe_questions,
        result=result,
        lesson=None,
        module=module,
    )


@cyber_bp.route("/quizzes")
@login_required
def quizzes_hub():
    """Cybersecurity Quiz Hub showing all 10 module assessments, lesson checks, and saved scores."""
    metrics = build_cybersecurity_metrics(current_user.id)
    return render_template("cyber/quizzes.html", metrics=metrics)


@cyber_bp.route("/practice")
def practice_zone():
    """Safe Interactive Cybersecurity Practice Zone featuring all 6 educational labs."""
    metrics = build_cybersecurity_metrics(_current_student_id())
    return render_template(
        "cyber/practice.html",
        metrics=metrics,
        phishing_cases=PRACTICE_PHISHING_CASES,
        secure_items=SECURE_OR_INSECURE_ITEMS,
        network_items=PRACTICE_NETWORK_CHALLENGES,
        scenario_items=PRACTICE_SCENARIO_CHALLENGES,
    )


@cyber_bp.route("/practice/record", methods=["POST"])
@login_required
def record_practice():
    """Award safe Practice Zone XP and Phishing Detective badge when completed."""
    activity = request.form.get("activity_name", "Cyber Practice").strip()
    passed = request.form.get("passed", "true").lower() == "true"
    sb_uid, token = _sb_tokens()
    outcome = record_practice_activity_xp(
        student_id=current_user.id,
        activity_name=activity,
        passed_score=passed,
        sb_uid=sb_uid,
        access_token=token,
    )
    flash(f"Saved Practice Lab completion for '{activity}' (+{outcome['xp_added']} XP)!", "success")
    for badge in outcome["new_badges"]:
        flash(f"Badge Unlocked: {badge['title']} (+{badge['xp_reward']} XP)!", "success")
    return redirect(url_for("cyber.practice_zone"))


@cyber_bp.route("/achievements")
@login_required
def achievements():
    """XP milestones, daily streak, earned/locked badges, certificates, and privacy-safe leaderboard."""
    metrics = build_cybersecurity_metrics(current_user.id)
    return render_template(
        "cyber/achievements.html",
        metrics=metrics,
        badge_catalog=BADGE_CATALOG,
    )


@cyber_bp.route("/progress")
@login_required
def my_progress():
    """Personal sequential path breakdown, resume link, recommended next lesson, and quiz history."""
    metrics = build_cybersecurity_metrics(current_user.id)
    return render_template("cyber/progress.html", metrics=metrics)


@cyber_bp.route("/certificate/<path_slug>")
@login_required
def certificate(path_slug: str):
    """Render verifiable printable completion certificate for completed Cybersecurity Learning Paths."""
    metrics = build_cybersecurity_metrics(current_user.id)
    path_data = next((p for p in metrics["path_summaries"] if p["slug"] == path_slug), None)
    if path_data is None:
        flash("Learning path certificate not found.", "warning")
        return redirect(url_for("cyber.achievements"))
    if not path_data["certificate_unlocked"]:
        flash(
            f"Complete all {path_data['total_lessons']} lessons in {path_data['title']} to unlock your certificate.",
            "warning",
        )
        return redirect(url_for("cyber.learning_path", path_slug=path_slug))

    return render_template(
        "cyber/certificate.html",
        path_data=path_data,
        student=current_user,
        metrics=metrics,
    )
