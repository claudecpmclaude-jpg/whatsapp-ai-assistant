FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data

# The SQLite file with bookings lives in /data so it survives container restarts.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir /data && chown appuser /data
USER appuser
ENV DATABASE_PATH=/data/assistant.db

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
