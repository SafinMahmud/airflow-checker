FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml .
COPY airflow ./airflow
RUN pip install --no-cache-dir -e .
RUN useradd app
USER app
CMD ["sh", "-c", "uvicorn airflow.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
