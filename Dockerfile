FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/pipeline HOST=0.0.0.0 PORT=8000 ROBOMIND_ENV=production
WORKDIR /app
COPY requirements-api.lock ./
RUN pip install --no-cache-dir -r requirements-api.lock
COPY pipeline/robomind ./pipeline/robomind
COPY web/public/data/manifest.json ./web/public/data/manifest.json
CMD ["python", "-c", "from robomind.sessions import main; main()"]
