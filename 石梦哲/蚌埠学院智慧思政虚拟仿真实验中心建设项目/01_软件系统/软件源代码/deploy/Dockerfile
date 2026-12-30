FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt requirements-production.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-production.txt

COPY . .
RUN python manage.py collectstatic --noinput

EXPOSE 8000
