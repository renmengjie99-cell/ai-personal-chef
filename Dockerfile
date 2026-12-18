# ---------- Stage 1: build the Next.js frontend as static files ----------
FROM node:22-bookworm-slim AS frontend
WORKDIR /fe
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Same-origin deployment: the backend serves the exported static files.
ENV NEXT_PUBLIC_API_BASE=""
RUN npm run build

# ---------- Stage 2: Python backend serving API + static frontend ----------
FROM python:3.11-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend /fe/out /app/app/static

EXPOSE 8001
ENV DEMO_MODE=1 \
    STORAGE_BACKEND=local

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
