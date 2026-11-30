"""
Django settings for the Fab2Make backend.

All deployment-specific values come from environment variables (or the
repo-root `.env` file in local development). See `.env.example`.

Hosting targets:
  - API: Google Cloud Run (container built from backend/Dockerfile)
  - Database: Neon Postgres with the pgvector extension (DATABASE_URL)
  - Images: served from the GitHub repo / GitHub Pages (MEDIA_BASE_URL)
"""

from pathlib import Path

import dj_database_url
from decouple import AutoConfig, Csv

BASE_DIR = Path(__file__).resolve().parent.parent  # app/backend
APP_ROOT = BASE_DIR.parent  # app repo (fab2make.github.io)

# Look for .env in the app repo root (local dev). On Cloud Run, real env vars are used.
config = AutoConfig(search_path=str(APP_ROOT))

# --- Core -------------------------------------------------------------------

SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv())

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "drf_spectacular",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "dj_rest_auth",
    "dj_rest_auth.registration",
    "papers.apps.PapersConfig",
    "users.apps.UsersConfig",
    "chat.apps.ChatConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database (Neon Postgres + pgvector) -------------------------------------

DATABASES = {
    "default": dj_database_url.config(
        default=config("DATABASE_URL", default=""),
        conn_max_age=config("DB_CONN_MAX_AGE", default=60, cast=int),
        conn_health_checks=True,
        ssl_require=config("DB_SSL_REQUIRE", default=True, cast=bool),
    )
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- Static files (admin only; the React app is on GitHub Pages) -------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- CORS / CSRF --------------------------------------------------------------

CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", default="http://localhost:5173", cast=Csv())
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="", cast=Csv())

# Cloud Run terminates TLS in front of the container.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Dataset + media (the fab2make-data repo) -----------------------------------
# Local checkout of the data repo, read by `manage.py sync_papers`
# (default: sibling folder ../data next to the app repo).
PAPERS_DATA_DIR = Path(config("FAB2MAKE_DATA_REPO", default=str(APP_ROOT.parent / "data"))).resolve() / "papers"

# Paper records store file paths relative to papers/<paper_id>/ ("images/Figure_1.webp",
# "paper.pdf"). The API turns them into absolute URLs:
#   {MEDIA_BASE_URL}/papers/<paper_id>/images/Figure_1.webp
# Production (data repo on GitHub Pages): https://fab2make.github.io/fab2make-data
# Local dev (vite serves the data repo):  http://localhost:5173/media
MEDIA_BASE_URL = config("MEDIA_BASE_URL", default="http://localhost:5173/media").rstrip("/")

# --- OpenAI -------------------------------------------------------------------

OPENAI_API_KEY = config("OPENAI_API_KEY", default="")

# Model IDs are configurable so a deprecation never needs a code change.
# Defaults follow OpenAI's deprecation page (checked 2026-11-29):
#   o4-mini-2025-04-16      -> shut down 2026-10-23
#   gpt-4.1-mini-2025-04-14 -> shuts down 2027-01-14 (replacement: gpt-6-luna)
OPENAI_MODEL_FAST = config("OPENAI_MODEL_FAST", default="gpt-6-luna")  # query rewrite, brainstorm
OPENAI_MODEL_CHAT = config("OPENAI_MODEL_CHAT", default="gpt-6.1-terra")  # paper chat, assistant
OPENAI_MODEL_SUMMARY = config("OPENAI_MODEL_SUMMARY", default="gpt-6.1-terra")  # blog / AI summary
# Must match the model the pipeline used for the stored embeddings (chunks.json).
OPENAI_EMBEDDING_MODEL = config("OPENAI_EMBEDDING_MODEL", default="text-embedding-3-small")
EMBEDDING_DIMENSIONS = 1536  # must match papers.PaperChunk.embedding

PROMPTS_DIR = BASE_DIR / "prompts"

# --- REST framework / auth ------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}

SITE_ID = 1

# django-allauth (65.x) — log in with email, no username, no email verification.
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_USER_MODEL_USERNAME_FIELD = "username"
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_UNIQUE_EMAIL = True
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": config("LOG_LEVEL", default="INFO")},
}
