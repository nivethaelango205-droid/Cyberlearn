"""
CyberLearn Cybersecurity Domain Service
---------------------------------------
Provides:
- Idempotent seeding of all 10 modules, 80 lessons, and 500 quiz questions.
- Sequential lesson unlocking & learning path progress analytics.
- Server-side multi-format quiz grading (`mcq`, `true_false`, `fill_blank`, `match`, `scenario`).
- XP points, daily learning streak, achievement badges, privacy-safe leaderboard, and certificates.
- Optional authenticated Supabase RLS mirror sync via user JWT (`supabase_service`).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import random
from typing import Any
import uuid

from sqlalchemy.exc import SQLAlchemyError

from cyber_domain.modules_advanced import ADVANCED_AND_SYSTEMS_MODULES
from cyber_domain.modules_beginner import BEGINNER_MODULES
from cyber_domain.modules_intermediate import INTERMEDIATE_MODULES_PART1
from cyber_domain.practice_data import BADGE_CATALOG, LEARNING_PATHS
from models import (
    CyberLesson,
    CyberLessonProgress,
    CyberModule,
    CyberQuizAnswer,
    CyberQuizAttempt,
    CyberQuizQuestion,
    CyberUserBadge,
    CyberUserXP,
    Student,
    db,
)
try:
    import supabase_service
except ImportError:
    supabase_service = None


ALL_CYBER_MODULES = (
    BEGINNER_MODULES + INTERMEDIATE_MODULES_PART1 + ADVANCED_AND_SYSTEMS_MODULES
)


def seed_cybersecurity_domain() -> tuple[int, int, int]:
    """
    Idempotently seed all 10 cybersecurity modules, 80 lessons, and 500 questions.
    Returns `(modules_added, lessons_added, questions_added)`.
    """
    modules_added = 0
    lessons_added = 0
    questions_added = 0

    existing_mods = {m.module_number: m for m in CyberModule.query.all()}
    existing_lessons = {l.slug: l for l in CyberLesson.query.all()}
    existing_q_keys = {
        (q.module_id, q.lesson_id, q.scope, q.question_text)
        for q in CyberQuizQuestion.query.all()
    }

    global_sort = 0
    for mod_data in ALL_CYBER_MODULES:
        mod_num = mod_data["module_number"]
        module = existing_mods.get(mod_num)
        if module is None:
            module = CyberModule(
                module_number=mod_num,
                slug=mod_data["slug"],
                title=mod_data["title"],
                level=mod_data["level"],
                learning_path=mod_data["learning_path"],
                description=mod_data["description"],
                estimated_minutes=mod_data["estimated_minutes"],
                interactive_tool=mod_data.get("interactive_tool", "none"),
            )
            db.session.add(module)
            db.session.flush()
            existing_mods[mod_num] = module
            modules_added += 1

        for lesson_data in mod_data["lessons"]:
            global_sort += 1
            slug = lesson_data["slug"]
            lesson = existing_lessons.get(slug)
            if lesson is None:
                payload = {
                    "diagram_type": lesson_data.get("diagram_type", "shield_layers"),
                    "introduction": lesson_data["introduction"],
                    "explanation": lesson_data["explanation"],
                    "definitions": lesson_data["definitions"],
                    "key_points": lesson_data["key_points"],
                    "real_world_examples": lesson_data["real_world_examples"],
                    "practical_applications": lesson_data["practical_applications"],
                    "common_mistakes": lesson_data["common_mistakes"],
                    "summary": lesson_data["summary"],
                }
                lesson = CyberLesson(
                    module_id=module.id,
                    lesson_number=lesson_data["lesson_number"],
                    slug=slug,
                    title=lesson_data["title"],
                    level=lesson_data["level"],
                    estimated_minutes=lesson_data["estimated_minutes"],
                    content_json=json.dumps(payload),
                    sort_order=global_sort,
                )
                db.session.add(lesson)
                db.session.flush()
                existing_lessons[slug] = lesson
                lessons_added += 1

            for q_idx, q_data in enumerate(lesson_data["questions"], start=1):
                q_key = (module.id, lesson.id, "lesson", q_data["question_text"])
                if q_key not in existing_q_keys:
                    db.session.add(
                        CyberQuizQuestion(
                            module_id=module.id,
                            lesson_id=lesson.id,
                            scope="lesson",
                            question_type=q_data["question_type"],
                            question_text=q_data["question_text"],
                            options_json=json.dumps(q_data.get("options", {})),
                            correct_answer_json=json.dumps(q_data["correct_answer"]),
                            explanation=q_data["explanation"],
                            sort_order=q_idx,
                        )
                    )
                    existing_q_keys.add(q_key)
                    questions_added += 1

        for a_idx, aq in enumerate(mod_data["assessment"], start=1):
            a_key = (module.id, None, "module", aq["question_text"])
            if a_key not in existing_q_keys:
                db.session.add(
                    CyberQuizQuestion(
                        module_id=module.id,
                        lesson_id=None,
                        scope="module",
                        question_type=aq["question_type"],
                        question_text=aq["question_text"],
                        options_json=json.dumps(aq.get("options", {})),
                        correct_answer_json=json.dumps(aq["correct_answer"]),
                        explanation=aq["explanation"],
                        sort_order=a_idx,
                    )
                )
                existing_q_keys.add(a_key)
                questions_added += 1

    db.session.commit()
    return modules_added, lessons_added, questions_added


_DOMAIN_SEEDED_URI: str = ""


def ensure_cyber_seeded() -> None:
    """Fast check ensuring Cybersecurity modules exist before rendering routes."""
    global _DOMAIN_SEEDED_URI
    from flask import current_app

    uri = str(current_app.config.get("SQLALCHEMY_DATABASE_URI") or "")
    if not current_app.config.get("TESTING") and _DOMAIN_SEEDED_URI == uri:
        return
    try:
        if CyberModule.query.count() < 10 or CyberLesson.query.count() < 80:
            seed_cybersecurity_domain()
        _DOMAIN_SEEDED_URI = uri
    except SQLAlchemyError:
        db.session.rollback()


def _get_or_create_xp(student_id: int) -> CyberUserXP:
    xp = CyberUserXP.query.filter_by(student_id=student_id).first()
    if xp is None:
        xp = CyberUserXP(student_id=student_id, total_xp=0, streak_days=0)
        db.session.add(xp)
        db.session.flush()
    return xp


def _touch_streak_and_add_xp(student_id: int, xp_delta: int) -> CyberUserXP:
    xp = _get_or_create_xp(student_id)
    today_str = datetime.now(timezone.utc).date().isoformat()
    yesterday_str = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()

    if xp.last_activity_date == today_str:
        pass
    elif xp.last_activity_date == yesterday_str:
        xp.streak_days += 1
        xp.last_activity_date = today_str
    else:
        xp.streak_days = 1
        xp.last_activity_date = today_str

    xp.total_xp += max(0, xp_delta)
    xp.updated_at = datetime.now(timezone.utc)
    return xp


def _sync_supabase_record(sb_uid: str, access_token: str, action: str, payload: dict[str, Any]) -> None:
    """Best-effort RLS-authenticated sync to Supabase tables when signed into Supabase."""
    if not supabase_service or not sb_uid or not access_token or not supabase_service.is_supabase_configured():
        return
    try:
        if action == "lesson_progress":
            supabase_service.sync_cyber_lesson_progress(sb_uid, access_token, payload)
        elif action == "quiz_attempt":
            supabase_service.sync_cyber_quiz_attempt(sb_uid, access_token, payload)
        elif action == "badges":
            supabase_service.sync_cyber_badges(sb_uid, access_token, payload["badges"])
        elif action == "xp":
            supabase_service.sync_cyber_xp(sb_uid, access_token, payload)
    except Exception:
        # Never block or crash user progress if remote optional Supabase tables aren't applied yet
        pass


def evaluate_and_award_badges(
    student_id: int,
    sb_uid: str = "",
    access_token: str = "",
    bonus_badge_slug: str | None = None,
) -> list[dict]:
    """Evaluate all Cybersecurity badge milestones and award newly unlocked badges."""
    existing = {b.badge_slug for b in CyberUserBadge.query.filter_by(student_id=student_id).all()}
    badge_map = {b["slug"]: b for b in BADGE_CATALOG}

    completed_ids = {
        p.lesson_id
        for p in CyberLessonProgress.query.filter_by(student_id=student_id, completed=True).all()
    }
    modules = CyberModule.query.order_by(CyberModule.module_number.asc()).all()
    completed_module_nums = {
        m.module_number
        for m in modules
        if m.lessons and all(l.id in completed_ids for l in m.lessons)
    }

    passed_quiz_count = CyberQuizAttempt.query.filter_by(student_id=student_id, passed=True).count()
    xp_rec = _get_or_create_xp(student_id)

    module_badges = {
        1: "cybersecurity-explorer",
        2: "network-learner",
        3: "password-guardian",
        4: "phishing-detective",
        5: "malware-defender",
        6: "appsec-apprentice",
        7: "ethical-guardian",
        8: "crypto-beginner",
        9: "device-sentinel",
    }

    to_award: list[str] = []
    for mod_num, slug in module_badges.items():
        if mod_num in completed_module_nums:
            to_award.append(slug)

    if bonus_badge_slug and bonus_badge_slug in badge_map:
        to_award.append(bonus_badge_slug)

    if passed_quiz_count >= 5:
        to_award.append("quiz-master")

    for path_def in LEARNING_PATHS:
        if all(m_num in completed_module_nums for m_num in path_def["modules"]):
            to_award.append("path-pathfinder")
            break

    if xp_rec.total_xp >= 500 or len(completed_module_nums) == len(modules):
        to_award.append("cybersecurity-champion")

    newly_earned: list[dict] = []
    for slug in dict.fromkeys(to_award):
        if slug not in existing and slug in badge_map:
            info = badge_map[slug]
            db.session.add(
                CyberUserBadge(
                    student_id=student_id,
                    badge_slug=slug,
                    badge_title=info["title"],
                )
            )
            xp_rec.total_xp += info["xp_reward"]
            newly_earned.append(info)
            existing.add(slug)

    if newly_earned:
        db.session.commit()
        _sync_supabase_record(
            sb_uid,
            access_token,
            "badges",
            {"badges": [{"badge_slug": b["slug"], "badge_title": b["title"]} for b in newly_earned]},
        )
        _sync_supabase_record(
            sb_uid,
            access_token,
            "xp",
            {
                "total_xp": xp_rec.total_xp,
                "streak_days": xp_rec.streak_days,
                "last_activity_date": xp_rec.last_activity_date,
            },
        )

    return newly_earned


def mark_cyber_lesson_completed(
    student_id: int,
    lesson: CyberLesson,
    sb_uid: str = "",
    access_token: str = "",
) -> tuple[bool, list[dict]]:
    """Mark a cybersecurity lesson completed cleanly without duplicates and award XP."""
    existing = CyberLessonProgress.query.filter_by(student_id=student_id, lesson_id=lesson.id).first()
    newly_completed = False
    if existing is None:
        db.session.add(CyberLessonProgress(student_id=student_id, lesson_id=lesson.id, completed=True))
        xp = _touch_streak_and_add_xp(student_id, 25)
        newly_completed = True
    elif not existing.completed:
        existing.completed = True
        existing.completed_at = datetime.now(timezone.utc)
        xp = _touch_streak_and_add_xp(student_id, 25)
        newly_completed = True
    else:
        xp = _get_or_create_xp(student_id)

    db.session.commit()

    if newly_completed:
        _sync_supabase_record(
            sb_uid,
            access_token,
            "lesson_progress",
            {"lesson_slug": lesson.slug, "completed": True},
        )
        _sync_supabase_record(
            sb_uid,
            access_token,
            "xp",
            {
                "total_xp": xp.total_xp,
                "streak_days": xp.streak_days,
                "last_activity_date": xp.last_activity_date,
            },
        )

    badges = evaluate_and_award_badges(student_id, sb_uid, access_token)
    return newly_completed, badges


def is_lesson_unlocked(lesson: CyberLesson, completed_ids: set[int]) -> bool:
    """
    Enforce sequential lesson unlocking within each module:
    Lesson 1 of any module starts unlocked (assuming Beginner Path starts unlocked,
    and Lesson N requires Lesson N-1 inside the same module to be completed).
    """
    if lesson.lesson_number <= 1:
        return True
    prev_lesson = CyberLesson.query.filter_by(
        module_id=lesson.module_id,
        lesson_number=lesson.lesson_number - 1,
    ).first()
    if prev_lesson is None:
        return True
    return prev_lesson.id in completed_ids


def serialize_safe_questions(questions: list[CyberQuizQuestion], shuffle: bool = True) -> list[dict]:
    """Serialize quiz questions without leaking correct answers before submission."""
    items = list(questions)
    if shuffle and len(items) > 1:
        random.shuffle(items)

    safe_list = []
    for q in items:
        opts = q.get_options()
        safe_opts = dict(opts)
        if q.question_type == "match" and isinstance(safe_opts.get("right"), list):
            right_shuffled = list(safe_opts["right"])
            random.shuffle(right_shuffled)
            safe_opts["right"] = right_shuffled
        safe_list.append(
            {
                "id": q.id,
                "question_type": q.question_type,
                "question_text": q.question_text,
                "options": safe_opts,
            }
        )
    return safe_list


def _normalize_text(val: str) -> str:
    return " ".join((val or "").strip().lower().split())


def grade_cyber_quiz(
    student_id: int,
    module: CyberModule,
    questions: list[CyberQuizQuestion],
    form_data,
    scope: str = "lesson",
    lesson: CyberLesson | None = None,
    sb_uid: str = "",
    access_token: str = "",
) -> dict:
    """
    Grade a multi-format quiz strictly on the server (1 pt correct, 0 pt incorrect, pass >= 70%),
    save `CyberQuizAttempt` + `CyberQuizAnswer` rows, award XP & badges, and optionally sync RLS.
    """
    score = 0
    total = len(questions)
    graded_items = []
    answer_rows = []

    for q in questions:
        correct_ans = q.get_correct_answer()
        q_opts = q.get_options()
        q_type = q.question_type
        is_correct = False
        student_val: Any = ""
        student_display = "No answer"
        correct_display = ""

        if q_type in ("mcq", "scenario", "true_false"):
            chosen = (form_data.get(f"q_{q.id}") or "").strip()
            student_val = chosen
            is_correct = _normalize_text(chosen) == _normalize_text(str(correct_ans))
            if q_type == "true_false":
                student_display = chosen or "Not selected"
                correct_display = str(correct_ans)
            else:
                student_display = f"{chosen}. {q_opts.get(chosen, '')}" if chosen else "Not selected"
                correct_display = f"{correct_ans}. {q_opts.get(str(correct_ans), '')}"
        elif q_type == "fill_blank":
            typed = (form_data.get(f"q_{q.id}") or "").strip()
            student_val = typed
            is_correct = _normalize_text(typed) == _normalize_text(str(correct_ans))
            student_display = typed or "(blank)"
            correct_display = str(correct_ans)
        elif q_type == "match":
            left_items = q_opts.get("left", [])
            submitted_pairs = {}
            all_matched = True
            for idx, left_label in enumerate(left_items):
                picked = (form_data.get(f"q_{q.id}_m_{idx}") or "").strip()
                submitted_pairs[left_label] = picked
                expected = correct_ans.get(left_label, "") if isinstance(correct_ans, dict) else ""
                if _normalize_text(picked) != _normalize_text(str(expected)):
                    all_matched = False
            student_val = submitted_pairs
            is_correct = bool(left_items) and all_matched
            student_display = "; ".join(f"{k} -> {v or '?'}" for k, v in submitted_pairs.items())
            correct_display = (
                "; ".join(f"{k} -> {v}" for k, v in correct_ans.items())
                if isinstance(correct_ans, dict)
                else str(correct_ans)
            )

        if is_correct:
            score += 1

        graded_items.append(
            {
                "question": q,
                "student_display": student_display,
                "correct_display": correct_display,
                "is_correct": is_correct,
            }
        )
        answer_rows.append(
            {
                "question_id": q.id,
                "student_answer": student_val,
                "is_correct": is_correct,
            }
        )

    percentage = round((score / total) * 100, 1) if total else 0.0
    passed = percentage >= 70.0

    attempt = CyberQuizAttempt(
        student_id=student_id,
        module_id=module.id,
        lesson_id=lesson.id if lesson else None,
        scope=scope,
        score=score,
        total_questions=total,
        percentage=percentage,
        passed=passed,
    )
    db.session.add(attempt)
    db.session.flush()

    for ar in answer_rows:
        db.session.add(
            CyberQuizAnswer(
                attempt_id=attempt.id,
                question_id=ar["question_id"],
                student_answer_json=json.dumps(ar["student_answer"]),
                is_correct=ar["is_correct"],
            )
        )

    xp_earned = 0
    if passed:
        xp_earned = 75 if scope == "module" else 30
    elif score > 0:
        xp_earned = 10

    xp_rec = _touch_streak_and_add_xp(student_id, xp_earned)
    db.session.commit()

    bonus_slug = "phishing-detective" if (module.module_number == 4 and passed) else None
    new_badges = evaluate_and_award_badges(student_id, sb_uid, access_token, bonus_badge_slug=bonus_slug)

    attempt_uuid = f"att-{attempt.id}-{uuid.uuid4().hex[:8]}"
    _sync_supabase_record(
        sb_uid,
        access_token,
        "quiz_attempt",
        {
            "attempt": {
                "id": attempt_uuid,
                "module_number": module.module_number,
                "lesson_slug": lesson.slug if lesson else None,
                "scope": scope,
                "score": score,
                "total_questions": total,
                "percentage": percentage,
                "passed": passed,
            },
            "answers": [
                {
                    "attempt_id": attempt_uuid,
                    "question_id": ar["question_id"],
                    "student_answer": ar["student_answer"],
                    "is_correct": ar["is_correct"],
                }
                for ar in answer_rows
            ],
        },
    )
    _sync_supabase_record(
        sb_uid,
        access_token,
        "xp",
        {
            "total_xp": xp_rec.total_xp,
            "streak_days": xp_rec.streak_days,
            "last_activity_date": xp_rec.last_activity_date,
        },
    )

    return {
        "attempt": attempt,
        "score": score,
        "total": total,
        "percentage": percentage,
        "passed": passed,
        "xp_earned": xp_earned,
        "new_badges": new_badges,
        "graded_items": graded_items,
    }


def record_practice_activity_xp(
    student_id: int,
    activity_name: str,
    passed_score: bool = True,
    sb_uid: str = "",
    access_token: str = "",
) -> dict:
    """Award safe educational practice XP and optional Phishing Detective badge."""
    xp_delta = 20 if passed_score else 10
    xp_rec = _touch_streak_and_add_xp(student_id, xp_delta)
    db.session.commit()

    bonus_slug = "phishing-detective" if ("phishing" in activity_name.lower() and passed_score) else None
    new_badges = evaluate_and_award_badges(student_id, sb_uid, access_token, bonus_badge_slug=bonus_slug)

    _sync_supabase_record(
        sb_uid,
        access_token,
        "xp",
        {
            "total_xp": xp_rec.total_xp,
            "streak_days": xp_rec.streak_days,
            "last_activity_date": xp_rec.last_activity_date,
        },
    )
    return {"xp_added": xp_delta, "total_xp": xp_rec.total_xp, "new_badges": new_badges}


def _load_domain_core(student_id: int | None):
    ensure_cyber_seeded()
    modules = CyberModule.query.order_by(CyberModule.module_number.asc()).all()
    all_lessons = CyberLesson.query.order_by(CyberLesson.sort_order.asc()).all()
    progress_rows = []
    quiz_attempts = []
    earned_badges = []
    xp_row = None
    if student_id:
        progress_rows = (
            CyberLessonProgress.query.filter_by(student_id=student_id, completed=True)
            .order_by(CyberLessonProgress.completed_at.desc())
            .all()
        )
        quiz_attempts = (
            CyberQuizAttempt.query.filter_by(student_id=student_id)
            .order_by(CyberQuizAttempt.attempted_at.desc())
            .all()
        )
        earned_badges = (
            CyberUserBadge.query.filter_by(student_id=student_id)
            .order_by(CyberUserBadge.earned_at.desc())
            .all()
        )
        xp_row = CyberUserXP.query.filter_by(student_id=student_id).first()
    return modules, all_lessons, progress_rows, quiz_attempts, earned_badges, xp_row


def build_cybersecurity_metrics(student_id: int | None) -> dict:
    """
    Build comprehensive Cybersecurity domain dashboard, path completion,
    resume pointer, streak, badges, certificates, and leaderboard metrics.
    """
    from sqlalchemy.exc import OperationalError

    try:
        modules, all_lessons, progress_rows, quiz_attempts, earned_badges, xp_row = _load_domain_core(student_id)
    except OperationalError:
        db.session.rollback()
        modules, all_lessons, progress_rows, quiz_attempts, earned_badges, xp_row = _load_domain_core(student_id)

    total_lessons = len(all_lessons)
    completed_ids = {p.lesson_id for p in progress_rows}
    recent_progress = progress_rows[:5]
    total_xp = xp_row.total_xp if xp_row else 0
    streak_days = xp_row.streak_days if xp_row else 0

    lessons_completed = len(completed_ids)
    overall_pct = round((lessons_completed / total_lessons) * 100, 1) if total_lessons else 0.0
    total_quizzes = len(quiz_attempts)
    avg_quiz_score = (
        round(sum(a.percentage for a in quiz_attempts) / total_quizzes, 1)
        if total_quizzes
        else None
    )

    # Group lessons and best module assessments in Python to avoid N+1 DB roundtrips
    lessons_by_mod: dict[int, list[CyberLesson]] = {}
    for l in all_lessons:
        lessons_by_mod.setdefault(l.module_id, []).append(l)

    best_assess_by_mod: dict[int, float] = {}
    for a in quiz_attempts:
        if a.scope == "module":
            prev = best_assess_by_mod.get(a.module_id)
            if prev is None or a.percentage > prev:
                best_assess_by_mod[a.module_id] = a.percentage

    # Next recommended lesson (first incomplete lesson in sequential order)
    next_lesson = next((l for l in all_lessons if l.id not in completed_ids), None)
    if next_lesson is None and all_lessons:
        next_lesson = all_lessons[0]

    # Per-module stats
    module_summaries = []
    completed_module_numbers: set[int] = set()
    for m in modules:
        m_lessons = lessons_by_mod.get(m.id, [])
        m_total = len(m_lessons)
        m_done = sum(1 for l in m_lessons if l.id in completed_ids)
        m_pct = round((m_done / m_total) * 100, 1) if m_total else 0.0
        m_done_flag = m_total > 0 and m_done == m_total
        if m_done_flag:
            completed_module_numbers.add(m.module_number)
        m_best_assess = best_assess_by_mod.get(m.id) if student_id else None
        module_summaries.append(
            {
                "module": m,
                "total_lessons": m_total,
                "completed_lessons": m_done,
                "completion_pct": m_pct,
                "is_completed": m_done_flag,
                "best_assessment_pct": m_best_assess,
            }
        )

    # Per-path stats & certificates
    path_summaries = []
    for p_def in LEARNING_PATHS:
        p_mods = [ms for ms in module_summaries if ms["module"].module_number in p_def["modules"]]
        p_total = sum(ms["total_lessons"] for ms in p_mods)
        p_done = sum(ms["completed_lessons"] for ms in p_mods)
        p_pct = round((p_done / p_total) * 100, 1) if p_total else 0.0
        unlocked_cert = p_total > 0 and p_done == p_total
        path_summaries.append(
            {
                **p_def,
                "modules_list": p_mods,
                "total_lessons": p_total,
                "completed_lessons": p_done,
                "completion_pct": p_pct,
                "certificate_unlocked": unlocked_cert,
            }
        )

    # Recently completed topic titles
    lesson_by_id = {l.id: l for l in all_lessons}
    recently_completed_lessons = [
        {
            "lesson": lesson_by_id[p.lesson_id],
            "completed_at": p.completed_at,
        }
        for p in recent_progress
        if p.lesson_id in lesson_by_id
    ]

    # Privacy-conscious leaderboard (no email addresses or full names)
    xp_top = (
        db.session.query(CyberUserXP, Student)
        .join(Student, CyberUserXP.student_id == Student.id)
        .order_by(CyberUserXP.total_xp.desc())
        .limit(10)
        .all()
    )
    leaderboard = []
    for idx, (xp_item, st) in enumerate(xp_top, start=1):
        parts = (st.full_name or "Learner").strip().split()
        first = parts[0] if parts else "Learner"
        last_initial = f" {parts[-1][0].upper()}." if len(parts) > 1 and parts[-1] else ""
        leaderboard.append(
            {
                "rank": idx,
                "display_name": f"{first}{last_initial}",
                "department": st.department or "CyberLearn Academy",
                "total_xp": xp_item.total_xp,
                "streak_days": xp_item.streak_days,
                "is_current_user": student_id == st.id,
            }
        )

    return {
        "total_modules": len(modules),
        "total_lessons": total_lessons,
        "lessons_completed": lessons_completed,
        "overall_pct": overall_pct,
        "total_quizzes": total_quizzes,
        "avg_quiz_score": avg_quiz_score,
        "total_xp": total_xp,
        "streak_days": streak_days,
        "completed_ids": completed_ids,
        "completed_module_numbers": completed_module_numbers,
        "next_lesson": next_lesson,
        "module_summaries": module_summaries,
        "path_summaries": path_summaries,
        "earned_badges": earned_badges,
        "earned_badge_slugs": {b.badge_slug for b in earned_badges},
        "recently_completed_lessons": recently_completed_lessons,
        "recent_attempts": quiz_attempts[:12],
        "leaderboard": leaderboard,
    }
