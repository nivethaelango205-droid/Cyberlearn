"""
CyberLearn - Database Initialization & Schema Verification Script
-----------------------------------------------------------------
Run this script locally after setting `DATABASE_URL` in `.env`:
    python init_db.py

It performs three steps:
1. Tests the actual PostgreSQL (Neon) connection using `SELECT 1`.
2. Creates all 7 tables defined in `models.py` (`students`, `lessons`,
   `quiz_questions`, `quiz_attempts`, `challenge_attempts`,
   `student_progress`, `password_reset_tokens`).
3. Applies idempotent column migrations if an older schema existed before
   Flask-Migrate was initialized.

For ongoing schema migrations, use Flask-Migrate commands:
    flask db init
    flask db migrate -m "Describe schema change"
    flask db upgrade
"""

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app import app
from models import db


LEGACY_MIGRATIONS = {
    "students": {
        "college_name": "ALTER TABLE students ADD COLUMN IF NOT EXISTS college_name VARCHAR(150) NOT NULL DEFAULT 'Not specified'",
        "department": "ALTER TABLE students ADD COLUMN IF NOT EXISTS department VARCHAR(100) NOT NULL DEFAULT 'Not specified'",
        "year_of_study": "ALTER TABLE students ADD COLUMN IF NOT EXISTS year_of_study VARCHAR(30) NOT NULL DEFAULT '1st Year'",
        "is_active": "ALTER TABLE students ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE",
        "updated_at": "ALTER TABLE students ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
    },
    "lessons": {
        "course_id": "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL",
        "estimated_minutes": "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS estimated_minutes INTEGER NOT NULL DEFAULT 15",
        "quiz_instructions": "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS quiz_instructions TEXT NOT NULL DEFAULT 'Read each scenario carefully and choose the safest cybersecurity answer.'",
        "is_published": "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS is_published BOOLEAN NOT NULL DEFAULT TRUE",
    },
    "quiz_questions": {
        "quiz_id": "ALTER TABLE quiz_questions ADD COLUMN IF NOT EXISTS quiz_id INTEGER REFERENCES quizzes(id) ON DELETE CASCADE",
        "topic": "ALTER TABLE quiz_questions ADD COLUMN IF NOT EXISTS topic VARCHAR(80) NOT NULL DEFAULT 'General'",
    },
    "quiz_attempts": {
        "quiz_id": "ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS quiz_id INTEGER REFERENCES quizzes(id) ON DELETE SET NULL",
        "topic": "ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS topic VARCHAR(80) NOT NULL DEFAULT 'General'",
        "percentage": "ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS percentage DOUBLE PRECISION NOT NULL DEFAULT 0.0",
    },
}


def initialize_database() -> None:
    """Verify PostgreSQL connectivity, create all 7 tables, and align legacy columns."""
    if not app.config.get("DATABASE_CONFIGURED"):
        print("[ERROR] DATABASE_URL is not configured in your .env file.")
        print("1. Copy .env.example to .env if you have not already.")
        print("2. Replace DATABASE_URL with your Neon PostgreSQL connection string (?sslmode=require).")
        raise SystemExit(1)

    with app.app_context():
        try:
            # 1. Verify live PostgreSQL connectivity
            db.session.execute(text("SELECT 1"))

            # 2. Create any missing tables defined in models.py
            db.create_all()

            # 3. Apply idempotent column migrations for older tables
            inspector = inspect(db.engine)
            existing_tables = set(inspector.get_table_names())
            added_columns = []

            for table_name, col_map in LEGACY_MIGRATIONS.items():
                if table_name not in existing_tables:
                    continue
                existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
                for col_name, alter_sql in col_map.items():
                    if col_name not in existing_cols:
                        db.session.execute(text(alter_sql))
                        added_columns.append(f"{table_name}.{col_name}")

            if added_columns:
                db.session.commit()
                print(f"[OK] Migrated missing columns: {', '.join(added_columns)}")

            tables = sorted(inspector.get_table_names())
            print("[OK] Connected to PostgreSQL successfully.")
            print(f"[OK] Verified tables ({len(tables)}): {', '.join(tables)}")
        except SQLAlchemyError as exc:
            db.session.rollback()
            print("[ERROR] Could not connect to or initialize PostgreSQL.")
            print(f"Error type: {exc.__class__.__name__}")
            print("Verify your Neon DATABASE_URL in .env includes valid credentials and ?sslmode=require.")
            raise SystemExit(1)


if __name__ == "__main__":
    initialize_database()
