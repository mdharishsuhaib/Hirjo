FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HIRJO_BEHIND_PROXY=1 \
    HIRJO_HOST=0.0.0.0 \
    HIRJO_PORT=8080

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir waitress==3.0.2

COPY recruitshield ./recruitshield
COPY artifacts ./artifacts
COPY results ./results

EXPOSE 8080

CMD ["python", "-m", "waitress", "--listen=0.0.0.0:8080", "recruitshield.web:app"]
