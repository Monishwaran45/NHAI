FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DPR_DATA_DIR=/data DPR_DB_PATH=/data/dpr_sentinel.sqlite3
VOLUME ["/data"]
EXPOSE 8000
CMD ["sh", "-c", "uvicorn dpr_sentinel.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
