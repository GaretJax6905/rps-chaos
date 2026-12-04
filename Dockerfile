# RPS Chaos — production image (same startup as Render)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    DATABASE_PATH=/data/rps_chaos.db

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the app code
COPY . .

# Run as a non-root user; /data holds the SQLite database
RUN useradd --create-home appuser && mkdir -p /data && chown -R appuser /data /app
USER appuser

VOLUME ["/data"]
EXPOSE 8000

# One worker because online rooms live in memory; threads handle players
CMD gunicorn --workers 1 --threads 8 --bind 0.0.0.0:$PORT app:app
