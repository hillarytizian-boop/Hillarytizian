FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sis12 ./sis12
COPY web ./web
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn sis12.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
