#!/bin/sh
# Container start-up for the backend (docker-compose.yml, render.yaml). Every step is safe to repeat on a restart.
set -eu
cd /app/backend

# Render gives the site's public address in RENDER_EXTERNAL_URL: password-reset links point there.
if [ -z "${FRONTEND_BASE_URL:-}" ] && [ -n "${RENDER_EXTERNAL_URL:-}" ]; then
  export FRONTEND_BASE_URL="$RENDER_EXTERNAL_URL"
fi

# 1. Create or upgrade the schema; the migrations also load the reference data and the skill dictionary.
alembic upgrade head

# 2. An admin account, if ADMIN_EMAIL is set (the password comes from ADMIN_PASSWORD).
if [ -n "${ADMIN_EMAIL:-}" ]; then
  python scripts/create_admin.py --email "$ADMIN_EMAIL" --if-missing
fi

# 3. SYNTHETIC demo data, if SEED_DEMO=1 and the database has no internships yet (password: DEMO_PASSWORD).
if [ "${SEED_DEMO:-0}" = "1" ]; then
  python scripts/seed.py --students "${SEED_STUDENTS:-100}" --internships "${SEED_INTERNSHIPS:-300}" --if-empty
fi

# 4. The API. One process: the embedding model and vector index are loaded once, at start-up.
# No access log: uvicorn would write the query string, which holds the password-reset token. The app logs each
# request itself, without the query (app/core/logging.py).
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
