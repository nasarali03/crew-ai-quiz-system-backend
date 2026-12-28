# CrewAI Quiz System Backend

FastAPI backend for automated quiz generation, student management, invitation-based quizzes, results, and video evaluation.

## Stack

- **FastAPI** and **Pydantic** API layer
- **PostgreSQL** relational database
- **SQLAlchemy 2.1.10** async ORM (`sqlalchemy[asyncio]`)
- **asyncpg** PostgreSQL driver
- **Alembic** database migrations
- **CrewAI + Groq/Gemini** quiz and email agents
- **JWT** admin authentication

## Quick Start

1. **Install dependencies**

   ```bash
   uv pip install --python .venv/bin/python -r requirements.txt
   # or, in an activated virtualenv:
   pip install -r requirements.txt
   ```

2. **Start PostgreSQL**

   ```bash
   docker run -d --name ai-quiz-postgres \
     -e POSTGRES_USER=quiz \
     -e POSTGRES_PASSWORD=quiz \
     -e POSTGRES_DB=quizdb \
     -p 127.0.0.1:5433:5432 \
     postgres:17-alpine
   ```

3. **Configure environment**

   Copy `.env.example` to `.env` and set `DATABASE_URL`:

   ```env
   DATABASE_URL=postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb
   PORT=8025
   FRONTEND_URL=http://localhost:3000
   JWT_SECRET=change-to-a-long-random-secret
   ```

4. **Apply database migrations**

   ```bash
   .venv/bin/alembic upgrade head
   ```

5. **Run the API**

   ```bash
   .venv/bin/python run.py
   # or
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8025
   ```

   Health check: `http://127.0.0.1:8025/health`

## Environment Variables

```env
ENVIRONMENT=development
HOST=0.0.0.0
PORT=8025
DATABASE_URL=postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb

FRONTEND_URL=http://localhost:3000
JWT_SECRET=change-me-to-a-long-random-secret
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440

# Required: emails of the super admins who approve professors
SUPER_ADMIN_EMAILS=you@example.com
# Required for Google login
GOOGLE_CLIENT_ID=

GROQ_API_KEY=your_groq_api_key
GOOGLE_API_KEY=your_google_api_key

SMTP_HOST=sandbox.smtp.mailtrap.io
SMTP_PORT=587
SMTP_USERNAME=your_smtp_username
SMTP_PASSWORD=your_smtp_password
SMTP_FROM_EMAIL=noreply@quizsystem.com
# SENDGRID_API_KEY=your_sendgrid_api_key
```

## Database

The relational schema is defined in `app/models/entities.py` and managed by Alembic in `alembic/versions/`.

Tables:

- `admins` — admin accounts and hashed passwords
- `students` — imported students
- `quizzes` — quiz settings owned by admins
- `questions` — questions with `JSONB` options
- `quiz_invitations` — unique invitation tokens, quiz/question snapshots (`JSONB`), and usage timestamps
- `quiz_answers` — submitted answers and correctness
- `quiz_results` — scores, percentages, and rankings
- `video_submissions` — submitted video URLs and processing state
- `video_transcripts` — transcripts and `JSONB` evaluation payloads

Useful commands:

```bash
.venv/bin/alembic revision --autogenerate -m "describe change"
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic downgrade -1
```

The admin dashboard routes use the seeded `default-admin-id` admin for backwards compatibility with the existing frontend. It is created automatically at startup and cannot log in with a password.

## API Overview

Interactive docs: `http://127.0.0.1:8025/docs`

### Authentication

- `POST /api/auth/register`
- `POST /api/auth/login` (OAuth2 form: `username` = email, `password`)
- `GET /api/auth/me`
- `POST /api/auth/google`

### Admin

- `POST /api/admin/upload-students` — Excel upload (`.xlsx`, `.xls`)
- `GET /api/admin/students`
- `POST /api/admin/create-quiz`
- `GET /api/admin/quizzes`
- `GET /api/admin/quizzes/{quiz_id}`
- `PUT /api/admin/quizzes/{quiz_id}`
- `PATCH /api/admin/quizzes/{quiz_id}` — activate/deactivate quiz
- `POST /api/admin/quiz/{quiz_id}/generate-questions`
- `GET /api/admin/quiz/{quiz_id}/questions`
- `POST /api/admin/quiz/{quiz_id}/send-invitations`
- `GET /api/admin/quiz/{quiz_id}/invitations`
- `GET /api/admin/invitations`
- `POST /api/admin/invitations/{invitation_id}/resend`
- `PUT /api/admin/invitations/{invitation_id}/mark-used`
- `GET /api/admin/quiz/{quiz_id}/results`
- `GET /api/admin/results`
- `GET /api/admin/quiz/{quiz_id}/export-results`

### Student Quiz

- `GET /api/quiz/{token}`
- `GET /api/quiz/{token}/questions`
- `GET /api/quiz/{token}/status`
- `POST /api/quiz/{token}/submit`

### Video

- `POST /api/video/submit?student_email=...`
- `GET /api/video/submissions`
- `GET /api/video/submission/{submission_id}/transcript`
- `POST /api/video/process-videos`
- `POST /api/video/final-ranking`
- `GET /api/video/rankings`

## Project Structure

```
backend/
├── app/
│   ├── agents/              # CrewAI agents
│   ├── api/                 # FastAPI routers
│   ├── models/
│   │   ├── entities.py      # SQLAlchemy ORM models
│   │   └── schemas.py       # Pydantic API schemas
│   ├── services/
│   │   ├── database_service.py
│   │   ├── admin_service.py
│   │   ├── auth_service.py
│   │   ├── quiz_service.py
│   │   └── video_service.py
│   ├── database.py          # Async engine/session and FastAPI dependency
│   └── main.py              # Application entry point
├── alembic/                 # Async Alembic environment and migrations
├── alembic.ini
├── requirements.txt
└── run.py
```

## Notes on External Services

Quiz generation, invitation emails, and video processing call external LLM/email/YouTube services. Database CRUD, tokenized quiz taking, scoring, and results work without those external calls. Configure real API keys to use the AI/email workflows.

## Professor accounts

1. A professor registers and verifies their email.
2. A super admin (`SUPER_ADMIN_EMAILS`) approves them on the **Professors** page.
3. The professor can then sign in.

In development, if email is not configured, the verification link is printed in the server log.

Approved professors currently share students, quizzes and videos; per-professor separation is not built yet.

## Tests

```bash
docker exec ai-quiz-postgres createdb -U quiz quizdb_test   # once
pip install -r requirements-dev.txt
python -m pytest
```
