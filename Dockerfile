# The hosted public demo: one service (API + built frontend) on the fake PayPal with stored AI replies.
# It never holds a key: .env is excluded from the build, and PUBLIC_DEMO refuses to start if a key is set.
# Local run:  docker build -t safepay-demo . && docker run --rm -p 8000:8000 safepay-demo  ->  http://localhost:8000

FROM node:24-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PUBLIC_DEMO=true \
    PAYPAL_MODE=fake \
    AI_PROVIDER=replay \
    AI_CACHE_DIR=demo/ai-cache \
    HOLD_TIMEOUT_SECONDS=120 \
    FRONTEND_DIST=frontend/dist \
    WORKSPACE_DIR=/tmp/safepay/workspaces \
    DATABASE_PATH=/tmp/safepay/unused.db \
    UPLOAD_DIR=/tmp/safepay/uploads \
    CORS_ORIGINS=""
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY demo/ai-cache demo/ai-cache
COPY demo/screenshots demo/screenshots
COPY demo/scenarios.json demo/scenarios.json
COPY --from=frontend /app/frontend/dist frontend/dist
RUN useradd --create-home safepay
USER safepay
WORKDIR /app/backend
EXPOSE 8000
# Render sets PORT. Its proxy sends the visitor's address in X-Forwarded-For, which the per-visitor rate limits use.
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
