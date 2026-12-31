"""Every environment variable the backend reads. Values come from the
environment first, then from backend/.env."""

from decouple import Csv, config

# Server
ENVIRONMENT = config("ENVIRONMENT", default="development")
HOST = config("HOST", default="0.0.0.0")
PORT = config("PORT", default=8025, cast=int)
RELOAD = config("RELOAD", default=True, cast=bool)

# Database and links
DATABASE_URL = config("DATABASE_URL", default="postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb")
FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:3000").rstrip("/")

# Sign-in
JWT_SECRET = config("JWT_SECRET")  # no default on purpose: the app stops if it is missing
JWT_ALGORITHM = config("JWT_ALGORITHM", default="HS256")
JWT_EXPIRE_MINUTES = config("JWT_EXPIRE_MINUTES", default=1440, cast=int)
SUPER_ADMIN_EMAILS = {
    email.lower() for email in config("SUPER_ADMIN_EMAILS", default="", cast=Csv()) if email
}
GOOGLE_CLIENT_ID = config("GOOGLE_CLIENT_ID", default="")

# AI
GROQ_API_KEY = config("GROQ_API_KEY", default="")
GOOGLE_API_KEY = config("GOOGLE_API_KEY", default="")
GROQ_MODEL = config("GROQ_MODEL", default="llama-3.1-8b-instant")
GROQ_TEMPERATURE = config("GROQ_TEMPERATURE", default=0.7, cast=float)

# Email
SMTP_HOST = config("SMTP_HOST", default="")
SMTP_PORT = config("SMTP_PORT", default=587, cast=int)
SMTP_USERNAME = config("SMTP_USERNAME", default="")
SMTP_PASSWORD = config("SMTP_PASSWORD", default="")
SMTP_FROM_EMAIL = config("SMTP_FROM_EMAIL", default="")
SENDGRID_API_KEY = config("SENDGRID_API_KEY", default="")
