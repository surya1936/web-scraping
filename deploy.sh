#!/usr/bin/env bash
# Idempotent production deploy. Run this ON the VPS (over SSH), in the
# repo root, as a user in the `docker` group. See DEPLOYMENT.md for the
# full first-time setup (firewall, DNS, secrets).
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env.production ]; then
  echo "ERROR: .env.production not found." >&2
  echo "Copy .env.production.example to .env.production and fill in real secrets first." >&2
  exit 1
fi

echo "==> Pulling latest code (if this is a git checkout)"
if [ -d .git ]; then
  git pull --ff-only
fi

echo "==> Building images"
docker compose --env-file .env.production -f docker-compose.prod.yml build

echo "==> Starting postgres + redis"
docker compose --env-file .env.production -f docker-compose.prod.yml up -d postgres redis

echo "==> Waiting for postgres to be healthy"
for i in $(seq 1 30); do
  status=$(docker inspect -f '{{.State.Health.Status}}' scraper_postgres 2>/dev/null || echo "starting")
  if [ "$status" = "healthy" ]; then
    break
  fi
  sleep 2
done

echo "==> Running database migrations"
docker compose --env-file .env.production -f docker-compose.prod.yml run --rm api alembic upgrade head

echo "==> Starting all services"
docker compose --env-file .env.production -f docker-compose.prod.yml up -d

echo "==> Waiting for API health check"
for i in $(seq 1 30); do
  if docker compose --env-file .env.production -f docker-compose.prod.yml exec -T api curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    echo "API is healthy."
    break
  fi
  sleep 2
done

echo "==> Current status"
docker compose --env-file .env.production -f docker-compose.prod.yml ps

echo "==> Done. Tail logs with: docker compose --env-file .env.production -f docker-compose.prod.yml logs -f"
