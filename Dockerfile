# Newsroom Django application — runnable on any Docker host / Playground
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    USE_SQLITE=1 \
    DJANGO_DEBUG=True \
    DJANGO_ALLOWED_HOSTS=* \
    DJANGO_SECRET_KEY=docker-insecure-change-me

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Migrate SQLite schema then serve on all interfaces
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py runserver 0.0.0.0:8000"]
