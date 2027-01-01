# One small image for Render's free plan (512 MB RAM): the API also serves the built website.
# It leaves out torch and the MiniLM model, so the recommender runs on its TF-IDF fallback (NFR-19).
# Build context is the repo root (see render.yaml). For the full version use docker-compose.yml.
FROM node:22.23.5-alpine AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_API_BASE_URL=/api/v1
RUN npm run build

FROM python:3.11.15-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

# Dependencies first, so code changes do not reinstall them; the two heavy ML packages are skipped
COPY ml/requirements.txt ml/requirements.txt
COPY backend/requirements.txt backend/requirements.txt
COPY deploy/constraints.txt deploy/constraints.txt
RUN grep -vE '^(torch|sentence-transformers)==' ml/requirements.txt > ml/requirements.light.txt \
 && pip install -r ml/requirements.light.txt -r backend/requirements.txt -c deploy/constraints.txt

COPY data/reference data/reference
COPY ml ml
COPY backend backend
RUN pip install --no-deps -e ml -e backend \
 && useradd --create-home --uid 10001 app \
 && mkdir -p /data/outbox && chown app /data/outbox \
 && chmod +x backend/docker/start.sh \
 && python -m compileall -q backend/app ml/recsys
COPY --from=web /app/frontend/dist /app/site

USER app
# CORS_ORIGINS: the site and the API share one address, so no other website is allowed to call the API.
# MALLOC_ARENA_MAX and the thread limits keep memory low on a small, single-CPU machine
ENV EMBEDDER=tfidf \
    FRONTEND_DIST=/app/site \
    MAIL_OUTBOX_DIR=/data/outbox \
    CORS_ORIGINS=[] \
    LOG_FORMAT=json \
    MALLOC_ARENA_MAX=2 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1
CMD ["backend/docker/start.sh"]
