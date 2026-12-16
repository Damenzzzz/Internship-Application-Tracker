FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt requirements-ai.txt ./
RUN python -m pip install --no-cache-dir -r requirements-ai.txt

COPY . .
RUN useradd --create-home tracker
USER tracker

EXPOSE 8000
CMD ["sh", "-ec", "alembic upgrade head && python -m scripts.seed_demo && exec uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
