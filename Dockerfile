FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libfreetype6 \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY open.py db.py ./
COPY templates/ templates/
COPY static/ static/
RUN mkdir -p instance

EXPOSE 8000

# Render sets PORT (often 10000); default 8000 for local Docker
CMD ["sh", "-c", "exec gunicorn -w 2 -b 0.0.0.0:${PORT:-8000} --timeout 120 open:app"]