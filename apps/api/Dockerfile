FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /work
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY alembic.ini .
COPY analytics analytics
COPY database database
COPY pipelines pipelines
COPY apps/api apps/api
CMD ["sh","-ec","alembic upgrade head && (test -f data/current.json || python -m pipelines.monitor) && exec uvicorn apps.api.main:app --host 0.0.0.0 --port 8000"]
