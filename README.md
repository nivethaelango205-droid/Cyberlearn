# CyberLearn – An Interactive Cybersecurity Learning & Awareness Platform

**Tagline:** *Learn Smart. Stay Safe. Be Cyber Aware.*

CyberLearn is a full-stack cybersecurity education and awareness web application built for college students and beginners using Python Flask, Flask-Login, Flask-WTF, Flask-Migrate, SQLAlchemy, and Neon PostgreSQL.

---

## Tech Stack
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (responsive dark navy, electric blue, and violet UI)
- **Backend:** Python 3.12+, Flask, Flask-Login, Flask-WTF (CSRF), Flask-Migrate, Werkzeug password hashing
- **Database:** PostgreSQL hosted on Neon (`DATABASE_URL` via `python-dotenv`)
- **Deployment:** Vercel (`api/index.py` + `vercel.json`) & GitHub

---

## Project Structure

```text
Cyber.Learn/
├── api/
│   └── index.py                # Vercel serverless WSGI entry point (exposes `app`)
├── static/
│   ├── css/style.css           # Responsive CyberLearn theme & component styles
│   └── js/main.js              # Navigation, Awareness Lab, form UX, quiz stepper
├── templates/
│   ├── base.html               # Shared layout, navigation, flash alerts, footer
│   ├── index.html              # Public homepage
│   ├── about.html              # About & How It Works page
│   ├── register.html           # Student registration form
│   ├── login.html              # Student login form
│   ├── dashboard.html          # Personalized PostgreSQL-backed dashboard
│   ├── profile.html            # Student profile view & edit form
│   ├── lessons.html            # Cyber Safety Learning Hub (8 lessons)
│   ├── lesson_detail.html      # Lesson reader, objectives, Prev/Next, completion
│   ├── phishing_challenge.html # Fictional Phishing Detective Challenge + history
│   ├── quiz_arena.html         # Topic-wise quiz directory + quiz history
│   ├── quiz_take.html          # Step-by-step quiz runner + server-graded results
│   └── report.html             # Smart Learning Report + Cyber Risk Learning Score
├── tests/
│   └── test_app.py             # Comprehensive backend & ORM test suite
├── .env.example                # Safe environment variable template
├── .gitignore                  # Protects .env, venv/, and cache files from GitHub
├── app.py                      # Main Flask application, auth, rate limit, routes
├── init_db.py                  # PostgreSQL connection test & table initialization
├── models.py                   # 7 SQLAlchemy models & constraints
├── README.md                   # Setup, migration, testing & deployment guide
├── requirements.txt            # Python dependencies
├── seed_db.py                  # Idempotent seeder (8 lessons + 24 quiz questions)
└── vercel.json                 # Vercel rewrite configuration
```

---

## Database Schema (7 PostgreSQL Tables)

1. `students` — `id`, `full_name`, `email` (unique), `college_name`, `department`, `year_of_study`, `password_hash`, `created_at`, `updated_at`
2. `lessons` — `id`, `title` (unique), `topic`, `description`, `lesson_content`, `difficulty`, `estimated_minutes`, `created_at`
3. `quiz_questions` — `id`, `lesson_id` (FK, optional), `topic`, `question`, `option_a`..`option_d`, `correct_answer`, `explanation`
4. `quiz_attempts` — `id`, `student_id` (FK), `lesson_id` (FK, optional), `topic`, `score`, `total_questions`, `percentage`, `attempted_at`
5. `challenge_attempts` — `id`, `student_id` (FK), `challenge_type`, `score`, `total_questions`, `attempted_at`
6. `student_progress` — `id`, `student_id` (FK), `lesson_id` (FK), `completion_status`, `completed_at`
7. `password_reset_tokens` — `id`, `student_id` (FK), `token_hash`, `expires_at`, `used_at`, `created_at`

---

## 1. Python Environment & Dependencies

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Windows Smart App Control Note:** `requirements.txt` pins `SQLAlchemy>=2.0.16,<2.1` because SQLAlchemy 2.1's compiled `_util_cy.pyd` extension can be blocked by Windows Application Control. On Windows, if needed, install pure-Python SQLAlchemy with:
> `pip install --force-reinstall --no-binary sqlalchemy "sqlalchemy>=2.0.16,<2.1"`

---

## 2. Neon PostgreSQL & Environment Variables

1. Create a free PostgreSQL database on [Neon](https://neon.tech) and copy the connection string (make sure it includes `?sslmode=require`).
2. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Generate a strong secret key and update `.env` (never commit `.env` to GitHub):
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   ```env
   SECRET_KEY=paste-generated-hex-key-here
   DATABASE_URL=postgresql://username:password@your-neon-host.neon.tech/neondb?sslmode=require
   FLASK_DEBUG=false
   ```

---

## 3. Database Initialization, Migrations & Seeding

### Option A: Quick Initialization (`init_db.py`)
```powershell
python init_db.py
python seed_db.py
```

### Option B: Flask-Migrate (Alembic Schema Migrations)
Once `.env` has your real `DATABASE_URL`:
```powershell
flask --app app db init
flask --app app db migrate -m "Initial CyberLearn schema"
flask --app app db upgrade
python seed_db.py
```

---

## 4. Running Locally & Testing

Start the local Flask server:
```powershell
python app.py
```
Open **`http://127.0.0.1:5000`**.

Run the automated backend test suite:
```powershell
python -m unittest tests.test_app -v
```

---

## 5. GitHub Upload

Verify `.env` is ignored before pushing:
```powershell
git status
git add .
git commit -m "Complete CyberLearn full-stack Flask and PostgreSQL integration"
git push -u origin main
```

---

## 6. Vercel Deployment & Limitations

- **Runtime Compatibility:** Vercel natively supports Python 3.12 (`api/index.py` exposes `app`, and `vercel.json` rewrites `/(.*)` to `/api/index`). Do **not** call `app.run()` inside `api/index.py`.
- **Environment Variables:** Add `SECRET_KEY` and `DATABASE_URL` in **Vercel Project Settings &rarr; Environment Variables** before deploying.
- **Database Setup:** Run `python init_db.py` (or `flask --app app db upgrade`) and `python seed_db.py` from your local terminal against your Neon `DATABASE_URL` prior to first production traffic.
- **Serverless Limitations:**
  - Vercel functions are stateless and read-only on disk — never use SQLite or local file writes in production.
  - In-memory login rate limiting resets across serverless cold starts/instances (for multi-instance production rate limiting, pair with Redis/Upstash later).
  - Idle Neon serverless connections are handled via `pool_pre_ping=True` and `pool_recycle=300` in `app.py`.
