# Web Scraping Service — Project Context

## Overview

This is a production-grade, queue-based web scraping service built with:
- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **Queue**: Celery + Redis (5 concurrent workers)
- **Frontend**: Next.js 14 (TypeScript, Tailwind CSS)
- **Scraping**: BeautifulSoup4 + Playwright
- **Infrastructure**: Docker Compose, Alembic migrations

## Architecture

```
Frontend (Next.js) → API (FastAPI) → PostgreSQL
                                  → Redis (Queue)
                                  → Celery Workers (5 max)
                                     ↓
                                  Markdown Files (/outputs)
```

**Data Flow:**
1. User submits URL via frontend
2. API creates job record (status: pending)
3. Job enqueued to Redis
4. Worker picks up task, scrapes URL with BeautifulSoup/Playwright
5. Saves result as .md file, updates job status (completed/failed)
6. Frontend polls GET /jobs/{id} every 2 seconds until done
7. User downloads markdown or views result

## Key Implementation Details

### Backend Structure

- **app/config.py**: Environment-based configuration (pydantic-settings)
- **app/database.py**: SQLAlchemy engine + session factory + Base class
- **app/models/job.py**: Job ORM model with status enum, UUID PK, timestamps
- **app/schemas/job.py**: Pydantic schemas (JobCreate, JobResponse, JobResultResponse)
- **app/services/scraper.py**: 
  - Tries fast HTTP path first (httpx)
  - Falls back to Playwright for JS-heavy sites
  - Detects JS requirement via heuristic (text length > 200 chars)
  - Returns structured dict: title, text, images, links, meta_tags, scraped_at
- **app/services/markdown.py**: Converts scraped data → structured markdown
- **app/worker/celery_app.py**: Celery config (JSON serialization, 5 concurrency, 1hr result expiry)
- **app/worker/tasks.py**: scrape_url task with:
  - Max 3 retries with exponential backoff (2x factor)
  - Jitter to prevent thundering herd
  - on_retry / on_failure callbacks update job status in DB
- **app/api/v1/jobs.py**: 5 endpoints (POST create, GET list, GET status, GET result, GET download)

### Frontend Structure

- **app/page.tsx**: State machine (idle → submitted → completed/failed) + layout
- **lib/api.ts**: 
  - TypeScript interfaces (Job, JobDetail, JobResult)
  - API client with native fetch
  - Custom APIError class for typed error handling
  - Functions: submitJob, getJobStatus, getJobResult, listJobs
- **components/UrlForm.tsx**: URL validation, submit, error display
- **components/JobStatus.tsx**: Poll GET /jobs/{id} every 2s, show badges
- **components/ResultPreview.tsx**: Display title, text preview, stats (images/links/meta), download link

### Database Schema

```sql
CREATE TABLE jobs (
  id UUID PRIMARY KEY,
  url VARCHAR(2048) NOT NULL,
  status ENUM('pending', 'in_progress', 'completed', 'failed'),
  result_path VARCHAR(2048),
  error VARCHAR(1024),
  retry_count INTEGER DEFAULT 0,
  scraped_data JSONB,
  created_at TIMESTAMP WITH TIME ZONE,
  updated_at TIMESTAMP WITH TIME ZONE
);
```

## Development Workflow

### Adding a Feature

1. **Backend**: Edit models/schemas → services → API routes
2. **Frontend**: Update components/pages → rebuild client
3. **DB Changes**: Create Alembic migration: `alembic revision --autogenerate -m "description"`
4. **Test**: Run locally in Docker Compose first

### Common Tasks

**Run migrations:**
```bash
cd backend
alembic upgrade head  # Apply all pending
alembic downgrade -1  # Revert last migration
```

**Start dev server:**
```bash
docker-compose up -d
# or locally:
cd backend && python -m uvicorn app.main:app --reload
cd frontend && npm run dev
```

**View logs:**
```bash
docker-compose logs -f worker
docker-compose logs -f api
docker-compose logs -f frontend
```

**Inspect Celery queue:**
```bash
celery -A app.worker.celery_app inspect active
celery -A app.worker.celery_app inspect reserved
```
***Add this under Deployment Checklist or Assumptions:***
- Playwright Chromium browser binaries are installed during Docker image build (`playwright install --with-deps chromium`)

## Important Constraints

- **Concurrency**: Celery worker runs with `--concurrency=5` (hard limit)
- **Retries**: Max 3 retries with exponential backoff (5s, 10s, 20s)
- **Timeout**: Scraping has 30s timeout (SCRAPE_TIMEOUT)
- **Task Time Limit**: 300s (CELERY_TASK_TIME_LIMIT), soft: 280s
- **Frontend Polling**: Every 2 seconds until job completes
- **File Storage**: Markdown files saved locally to `/outputs/`, not S3
- **No Auth**: API endpoints are public (for internal/demo use)

## Assumptions

- PostgreSQL available (configured via DATABASE_URL)
- Redis available (configured via REDIS_URL)
- Playwright chromium installed in Docker
- Static files served by Next.js (no separate nginx)
- All workers on same machine (no distributed setup)
- Job results expire after 1 hour in Redis

## Error Handling

**Backend:**
- 400: Bad request (invalid URL, missing field)
- 404: Job not found
- 500: Scraping failed, database error, file I/O error
- All errors return JSON: `{ "error": "message" }`

**Frontend:**
- APIError class captures status + detail
- UI shows error banner on submission failure
- Result page shows error message if job failed

## Testing

**Manual:**
```bash
# Submit job via curl
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'

# Poll status
curl http://localhost:8000/api/v1/jobs/{job_id}

# Get result
curl http://localhost:8000/api/v1/jobs/{job_id}/result
```

**Load testing**: Use locust or ab with concurrent requests to /jobs

## Performance Tuning

- **DB Pool**: size=10, max_overflow=20 (adjust if many workers)
- **Playwright Cache**: Uses $PLAYWRIGHT_BROWSERS_PATH for persistent cache
- **Celery Prefetch**: multiplier=1 (prevents task hoarding)
- **Worker Recycle**: max_tasks_per_child=100 (prevents memory leaks)
- **Static Scrape First**: Fast path for non-JS sites saves time

## Deployment Checklist

- [ ] Set strong DATABASE_URL password
- [ ] Set REDIS_URL to managed Redis service
- [ ] Configure OUTPUT_DIR to persistent volume
- [ ] Enable HTTPS on API + frontend
- [ ] Add authentication (OAuth2, API keys)
- [ ] Set up monitoring (Prometheus, Grafana)
- [ ] Configure log aggregation (ELK, Datadog)
- [ ] Set up automated backups for PostgreSQL
- [ ] Use managed services (RDS, ElastiCache)
- [ ] Add rate limiting / DDoS protection
- [ ] Configure horizontal scaling for workers

## Known Limitations

- **JS Detection Heuristic**: Falls back to Playwright if text < 200 chars (not perfect)
- **Single Region**: All workers on one machine
- **No Request Deduplication**: Same URL submitted twice = two jobs
- **Chromium Only**: No Firefox or WebKit support
- **No Rate Limiting**: Can be abused
- **Local Storage**: No CDN, files stored locally

## Future Improvements

- [ ] Add authentication (JWT, OAuth2)
- [ ] Implement rate limiting per IP/user
- [ ] Add request deduplication
- [ ] Support multiple browsers (Firefox, WebKit)
- [ ] Distributed workers (Kubernetes)
- [ ] S3 backend for results
- [ ] Result caching layer
- [ ] Webhook notifications on job completion
- [ ] Advanced scraping options (custom selectors, follow links)
- [ ] Result analytics dashboard
