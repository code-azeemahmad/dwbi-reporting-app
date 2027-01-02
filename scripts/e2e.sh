#!/usr/bin/env bash
# Browser E2E (Playwright) against an isolated, throwaway local stack.
#
#   API      http://localhost:8001  local PostgreSQL database facility_issues_e2e
#                                   (reset + demo-seeded each run), local file storage
#            facility_issues_e2e_warehouse holds made-up analytics data
#   Web      http://localhost:3001  production build of the frontend
#   Browser  official Playwright image (Chromium + system libraries)
#
# Never touches Supabase or the development/test databases: the API container's
# DATABASE_URL is derived from TEST_DATABASE_URL with "_e2e" in place of "_test",
# STORAGE_BACKEND is forced to local, and the reset helper refuses non-local or
# non-*_e2e databases. The dev stack on :3000/:8000 keeps running.
#
# Usage: scripts/e2e.sh [playwright args...]   e.g. scripts/e2e.sh -g "teacher"
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLAYWRIGHT_IMAGE="mcr.microsoft.com/playwright:v1.65.2-noble"  # keep in step with @playwright/test
API_CONTAINER="dwbi-e2e-api"
WEB_CONTAINER="dwbi-e2e-web"
API_URL="http://localhost:8001"
WEB_URL="http://localhost:3001"
STARTUP_TIMEOUT_SECONDS=900
USER_IDS="$(id -u):$(id -g)"

# Throwaway credentials for the seeded demo accounts; never real ones.
E2E_PASSWORD="e2e-$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"
export E2E_PASSWORD

cleanup() {
  docker rm -f "$API_CONTAINER" "$WEB_CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

wait_for() {
  local url="$1" name="$2" container="$3" waited=0
  until curl -fs -o /dev/null --max-time 5 "$url"; do
    if ! docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null | grep -q true; then
      echo "$name exited during startup; last log lines:" >&2
      docker logs --tail 40 "$container" >&2 || true
      exit 1
    fi
    if (( waited >= STARTUP_TIMEOUT_SECONDS )); then
      echo "$name did not start within ${STARTUP_TIMEOUT_SECONDS}s" >&2
      docker logs --tail 40 "$container" >&2 || true
      exit 1
    fi
    sleep 3
    waited=$((waited + 3))
  done
  echo "$name is up at $url"
}

cd "$ROOT"
cleanup
docker compose up -d --wait db

echo "Starting E2E API (fresh facility_issues_e2e database, demo seed)..."
docker compose run -d --rm --no-deps --name "$API_CONTAINER" \
  -p 127.0.0.1:8001:8000 \
  -e APP_ENV=local \
  -e STORAGE_BACKEND=local \
  -e LOCAL_STORAGE_ROOT=/tmp/e2e-objects \
  -e SUPABASE_URL= -e SUPABASE_SECRET_KEY= \
  -e AI_PROVIDER=ollama -e OLLAMA_BASE_URL=http://127.0.0.1:11434 -e GEMINI_API_KEY= \
  -e CORS_ORIGINS="$WEB_URL" \
  -e LOGIN_RATE_LIMIT_ATTEMPTS=10000 \
  -e SEED_ADMIN_EMAIL=admin@example.edu \
  -e SEED_ADMIN_PASSWORD="$E2E_PASSWORD" \
  -e SEED_DEMO_PASSWORD="$E2E_PASSWORD" \
  backend sh -c '
    set -e
    export DATABASE_URL="${TEST_DATABASE_URL%_test}_e2e"
    export E2E_DATABASE_URL="$DATABASE_URL"
    python scripts/e2e_reset_db.py
    alembic upgrade head
    python -m app.cli seed --demo
    # A small warehouse of its own (facility_issues_e2e_warehouse) for the analytics pages.
    WAREHOUSE_DATABASE_URL="$(PYTHONPATH=. python scripts/e2e_warehouse.py)"
    export WAREHOUSE_DATABASE_URL
    python scripts/e2e_ollama.py &  # a stand-in: no model is used in these tests
    exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
  ' >/dev/null

echo "Building and starting the E2E frontend (production build)..."
docker run -d --rm --name "$WEB_CONTAINER" --user "$USER_IDS" \
  -e HOME=/tmp -e NEXT_TELEMETRY_DISABLED=1 \
  -e NEXT_PUBLIC_API_BASE_URL="$API_URL" \
  -p 127.0.0.1:3001:3001 \
  -v "$ROOT/frontend":/app -w /app \
  node:22-slim sh -c '
    set -e
    npx next build
    cp -r .next/static .next/standalone/.next/
    cp -r public .next/standalone/
    PORT=3001 HOSTNAME=0.0.0.0 exec node .next/standalone/server.js
  ' >/dev/null

wait_for "$API_URL/api/v1/health/ready" "E2E API" "$API_CONTAINER"
wait_for "$WEB_URL/login" "E2E frontend" "$WEB_CONTAINER"

# Warm-up: the first sign-in on a cold stack (first Argon2 hash, first DB connections,
# first page render) can take several seconds on a small machine.
echo "Warming up sign-in and the first pages..."
python3 -c 'import json,os; print(json.dumps({"email":"teacher@example.edu","password":os.environ["E2E_PASSWORD"]}))' \
  | curl -fs -o /dev/null --max-time 60 -H "Origin: $WEB_URL" -H "Content-Type: application/json" \
      --data-binary @- "$API_URL/api/v1/auth/login" || echo "warm-up sign-in failed (continuing)" >&2
for path in /login /dashboard /issues; do
  curl -fs -o /dev/null --max-time 60 "$WEB_URL$path" || true
done

echo "Running Playwright..."
docker run --rm --network host --user "$USER_IDS" \
  -e HOME=/tmp -e CI=1 \
  -e E2E_BASE_URL="$WEB_URL" -e E2E_API_URL="$API_URL" -e E2E_PASSWORD \
  -v "$ROOT/frontend":/app -w /app \
  "$PLAYWRIGHT_IMAGE" npx playwright test "$@"
