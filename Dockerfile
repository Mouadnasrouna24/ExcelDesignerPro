# Single-container Deplexo deployment: Vite SPA + Nginx + FastAPI/Uvicorn.
# backend/Dockerfile, frontend/Dockerfile and docker-compose.yml remain unchanged
# for local/Compose deployments.

FROM node:20-alpine AS frontend-build

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY --from=frontend-build /app/frontend/dist /usr/share/nginx/html
COPY deploy/nginx.conf.template /app/deploy/nginx.conf.template
COPY deploy/entrypoint.sh /app/deploy/entrypoint.sh
COPY deploy/healthcheck.py /app/deploy/healthcheck.py

RUN useradd --create-home --shell /bin/sh appuser \
    && mkdir -p /tmp/edp_exports /tmp/nginx \
    && chown -R appuser:appuser /app /usr/share/nginx/html /tmp/edp_exports /tmp/nginx \
    && chmod +x /app/deploy/entrypoint.sh

USER appuser

ENV TEMP_DIR=/tmp/edp_exports

EXPOSE 3000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
    CMD ["python", "/app/deploy/healthcheck.py"]

CMD ["sh", "/app/deploy/entrypoint.sh"]
