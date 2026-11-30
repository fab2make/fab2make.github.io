# Django API image for Google Cloud Run.
#   docker build -t fab2make-api backend/
#   gcloud run deploy fab2make-api --source backend/ --region <region> \
#       --set-env-vars ... --set-secrets SECRET_KEY=...,DATABASE_URL=...,OPENAI_API_KEY=...
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# collectstatic only needs *some* secret at build time; the real one is injected at runtime.
RUN SECRET_KEY=build-only DATABASE_URL=postgres://x@localhost/x python manage.py collectstatic --noinput

# Cloud Run sends SIGTERM and expects the server on $PORT.
# Streaming chat responses hold a worker, so use threads.
CMD exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT} --workers 2 --threads 8 --timeout 300
