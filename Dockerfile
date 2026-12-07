FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY dpr-sentinel-backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dpr-sentinel-backend/ .
ENV DPR_DATA_DIR=/tmp/dpr_data DPR_DB_PATH=/tmp/dpr_data/dpr_sentinel.sqlite3 DPR_OCR_ENGINE=tesseract
EXPOSE 8000
CMD ["sh", "-c", "uvicorn dpr_sentinel.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
