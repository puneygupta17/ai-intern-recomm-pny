# Backend image: FastAPI + the recommender package + the MiniLM model, CPU only.
# Build context is the repo root (see docker-compose.yml), because the backend needs ml/ and data/reference/.
FROM python:3.11.15-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf

WORKDIR /app

# 1. Dependencies first, so code changes do not reinstall them. torch comes from PyTorch's CPU-only index
#    (the default Linux x86_64 wheel pulls in CUDA libraries, gigabytes this app never uses).
COPY ml/requirements.txt ml/requirements.txt
COPY backend/requirements.txt backend/requirements.txt
COPY deploy/constraints.txt deploy/constraints.txt
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu \
 && pip install -r ml/requirements.txt -r backend/requirements.txt -c deploy/constraints.txt

# 2. The embedding model, downloaded once at build time; the container then runs offline (NFR-23).
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', device='cpu')"
ENV HF_HUB_OFFLINE=1

# 3. The code. The repo layout is kept (/app/backend, /app/ml, /app/data) because settings and the data
#    generator find files relative to the repo root.
COPY data/reference data/reference
COPY ml ml
COPY backend backend
RUN pip install --no-deps -e ml -e backend

# 4. SYNTHETIC demo dataset (Phase 4 generator, seed 42), used only if SEED_DEMO=1.
RUN cd ml && python -m datagen.generate

# 5. Run as an unprivileged user; /data/outbox is a volume (e-mails saved when there is no SMTP_HOST).
RUN useradd --create-home --uid 10001 app \
 && mkdir -p /data/outbox \
 && chown -R app /data /app/data /opt/hf \
 && chmod +x backend/docker/start.sh
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=6 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health').status == 200 else 1)"
CMD ["backend/docker/start.sh"]
