# CrewAI Quiz System Backend Setup

## Overview

The backend is built with:

- **FastAPI** — REST API
- **PostgreSQL 17** — relational database
- **SQLAlchemy 2.1.10 async ORM** — data access
- **Alembic** — schema migrations
- **asyncpg** — PostgreSQL driver
- **CrewAI + Groq/Gemini** — quiz/email agents
- **YouTube Transcript API** — video processing
- **SendGrid/Brevo/SMTP** — email delivery

## Prerequisites

- Python 3.11+
- PostgreSQL 17 (or a running PostgreSQL server)
- Groq and/or Google Gemini API key for AI generation
- Email provider credentials
- YouTube transcript access for video processing

## Installation

1. **Install Python dependencies**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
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

   ```bash
   cp .env.example .env
   ```

   Set `DATABASE_URL` and API keys in `.env`:

   ```env
   DATABASE_URL=postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb
   PORT=8025
   FRONTEND_URL=http://localhost:3000
   JWT_SECRET=change-me-to-a-long-random-secret
   GROQ_API_KEY=your_groq_api_key
   GOOGLE_API_KEY=your_google_api_key
   SMTP_HOST=sandbox.smtp.mailtrap.io
   SMTP_PORT=587
   SMTP_USERNAME=your_smtp_username
   SMTP_PASSWORD=your_smtp_password
   SMTP_FROM_EMAIL=noreply@quizsystem.com
   ```

4. **Run migrations**

   ```bash
   alembic upgrade head
   ```

   This creates `admins`, `students`, `quizzes`, `questions`, `quiz_invitations`, `quiz_answers`, `quiz_results`, `video_submissions`, and `video_transcripts`.

5. **Start the API**

   ```bash
   python run.py
   # or
   uvicorn app.main:app --host 127.0.0.1 --port 8025
   ```

## Environment Variables

```env
ENVIRONMENT=development
HOST=0.0.0.0
PORT=8025
RELOAD=true
DEBUG=true
DATABASE_URL=postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb

FRONTEND_URL=http://localhost:3000
JWT_SECRET=your_jwt_secret_key_here
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440

# Required: emails of the super admins who approve professors
SUPER_ADMIN_EMAILS=you@example.com
# Required for Google login
GOOGLE_CLIENT_ID=

GROQ_API_KEY=your_groq_api_key_here
GOOGLE_API_KEY=your_google_api_key_here

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@gmail.com
# SENDGRID_API_KEY=your_sendgrid_api_key_here
```

If `DATABASE_URL` starts with `postgresql://` or `postgres://`, the application automatically upgrades it to the `postgresql+asyncpg://` driver.

## API Endpoints

### Authentication

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/auth/google`

### Admin Management

- `POST /api/admin/upload-students`
- `GET /api/admin/students`
- `POST /api/admin/create-quiz`
- `GET /api/admin/quizzes`
- `GET /api/admin/quizzes/{quiz_id}`
- `PUT /api/admin/quizzes/{quiz_id}`
- `PATCH /api/admin/quizzes/{quiz_id}`
- `POST /api/admin/quiz/{quiz_id}/generate-questions`
- `GET /api/admin/quiz/{quiz_id}/questions`
- `POST /api/admin/quiz/{quiz_id}/send-invitations`
- `GET /api/admin/invitations`
- `GET /api/admin/quiz/{quiz_id}/invitations`
- `POST /api/admin/invitations/{invitation_id}/resend`
- `PUT /api/admin/invitations/{invitation_id}/mark-used`
- `GET /api/admin/quiz/{quiz_id}/results`
- `GET /api/admin/results`
- `GET /api/admin/quiz/{quiz_id}/export-results`

### Quiz System

- `GET /api/quiz/{token}`
- `GET /api/quiz/{token}/questions`
- `POST /api/quiz/{token}/submit`
- `GET /api/quiz/{token}/status`

### Video System

- `POST /api/video/submit`
- `GET /api/video/submissions`
- `GET /api/video/submission/{submission_id}/transcript`
- `POST /api/video/process-videos`
- `POST /api/video/final-ranking`
- `GET /api/video/rankings`

## Database Migrations

Alembic uses the async SQLAlchemy environment in `alembic/env.py`.

```bash
# Apply all migrations
alembic upgrade head

# Create a migration after changing app/models/entities.py
alembic revision --autogenerate -m "describe schema change"

# Check current revision
alembic current
```

At startup the API verifies PostgreSQL connectivity and ensures the fixed development admin (`default-admin-id`) exists for the admin dashboard endpoints.

## Testing

```bash
# Health check
curl http://127.0.0.1:8025/health

# Register admin
curl -X POST http://127.0.0.1:8025/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"password","name":"Admin"}'

# Login
curl -X POST http://127.0.0.1:8025/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@example.com&password=password"
```

## Troubleshooting

- **Database connection error** — verify PostgreSQL is running and `DATABASE_URL` is correct.
- **Missing tables** — run `alembic upgrade head`.
- **AI generation failures** — verify `GROQ_API_KEY` or `GOOGLE_API_KEY`.
- **Invitation emails not sending** — verify SMTP/SendGrid/Brevo settings.
- **CORS errors** — set `FRONTEND_URL` to the frontend origin.
