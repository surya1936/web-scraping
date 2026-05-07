# Web Scraping Service

A production-grade, queue-based web scraping service built with FastAPI, Celery, Redis, and PostgreSQL.

## Features

- **FastAPI Backend**: RESTful API for job management
- **Celery Queue**: Asynchronous task processing with Redis broker
- **Concurrent Workers**: Up to 5 concurrent scraping workers with exponential backoff retry logic
- **Playwright Support**: Handles both static HTML and JavaScript-rendered pages
- **BeautifulSoup Parser**: Extracts title, text, images, links, and meta tags
- **Markdown Export**: Saves scraped content as structured Markdown files
- **PostgreSQL Database**: Persistent job storage with SQLAlchemy ORM
- **Next.js Frontend**: Modern React UI with real-time job polling
- **Docker Compose**: Full stack containerization
- **Type Safety**: TypeScript frontend + Python type hints throughout

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Frontend (Next.js)                │
│         - URL submission form                       │
│         - Real-time job status polling              │
│         - Result preview & download                 │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│              API (FastAPI)                          │
│  POST   /api/v1/jobs               - Create job     │
│  GET    /api/v1/jobs               - List jobs      │
│  GET    /api/v1/jobs/{id}          - Get status     │
│  GET    /api/v1/jobs/{id}/result   - Get result     │
│  GET    /api/v1/jobs/{id}/download - Download .md   │
└──────┬──────────────────────────────┬───────────────┘
       │                              │
       ▼                              ▼
┌─────────────────┐          ┌──────────────────┐
│   PostgreSQL    │          │  Redis Queue     │
│  - Job State    │          │  - Task Broker   │
│  - Results      │          │  - Result Store  │
└─────────────────┘          └──────┬───────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
            ┌──────────────┬──────────────┬──────────────┐
            │   Worker 1   │   Worker 2   │   Worker N   │
            │ (Concurrency │ (Concurrency │ (Concurrency │
            │    =5)       │    =5)       │    =5)       │
            │              │              │              │
            │ Playwright   │ Playwright   │ Playwright   │
            │ BeautifulSoup│ BeautifulSoup│ BeautifulSoup│
            └──────────────┴──────────────┴──────────────┘
                    │               │               │
                    └───────────────┼───────────────┘
                                    ▼
                            ┌──────────────────┐
                            │   /outputs       │
                            │  Markdown Files  │
                            └──────────────────┘
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Or: Python 3.11+, Node.js 18+, PostgreSQL 15, Redis 7

### With Docker Compose

```bash
# Clone and navigate to project
cd web-scraping-service-assignment

# Start all services
docker-compose up -d

# Wait for services to be healthy (~30s)
docker-compose ps

# Access services
Frontend:  http://localhost:3000
API:       http://localhost:8000
API Docs:  http://localhost:8000/docs
```

### Local Development

#### Backend Setup

```bash
cd backend

# Create venv
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Set up environment
cp ../.env.example .env
# Edit .env with local database/redis URLs

# Run migrations (if using Alembic)
# alembic upgrade head

# Start API
python -m uvicorn app.main:app --reload

# In another terminal, start worker
celery -A app.worker.celery_app worker --loglevel=info --concurrency=5
```

#### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Set environment (update NEXT_PUBLIC_API_URL if needed)
echo "NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1" > .env.local

# Start dev server
npm run dev

# Open http://localhost:3000
```


## Assumptions & Limitations

- **No authentication**: API endpoints are open, suitable for internal/local use only
- **Local file storage**: Scraped `.md` files stored in Docker volume, not S3
- **JS detection**: Playwright fallback triggered by text length heuristic, not perfect
- **Single region**: No distributed worker setup, all workers on one machine
- **Chromium only**: Playwright uses Chromium, not Firefox or WebKit
- **No rate limiting**: No per-IP or per-URL rate limiting on the API

## Environment Variables

See `.env.example` for all configuration options. Key variables:

**Backend:**
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis broker URL
- `CELERY_BROKER_URL` - Celery task broker
- `CELERY_RESULT_BACKEND` - Celery result backend
- `WORKER_CONCURRENCY` - Max concurrent workers (default: 5)
- `MAX_RETRIES` - Retry attempts on failure (default: 3)
- `SCRAPE_TIMEOUT` - Scraping timeout in seconds (default: 30)

**Frontend:**
- `NEXT_PUBLIC_API_URL` - API endpoint for browser (default: http://localhost:8000/api/v1)
- `INTERNAL_API_URL` - API endpoint for server-side (default: http://api:8000/api/v1)

## API Endpoints

### Create Scraping Job
```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'

# Response:
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "url": "https://example.com",
  "status": "PENDING",
  "retry_count": 0,
  "created_at": "2024-05-06T10:00:00Z",
  "updated_at": "2024-05-06T10:00:00Z"
}
```

### Get Job Status
```bash
curl http://localhost:8000/api/v1/jobs/{job_id}

# Response:
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "url": "https://example.com",
  "status": "in_progress",
  "retry_count": 0,
  "created_at": "2024-05-06T10:00:00Z",
  "updated_at": "2024-05-06T10:00:05Z"
}
```

### Get Scraped Result
```bash
curl http://localhost:8000/api/v1/jobs/{job_id}/result

# Response (when completed):
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "url": "https://example.com",
  "status": "completed",
  "scraped_data": {
    "title": "Example Domain",
    "text": "...",
    "images": [...],
    "links": [...],
    "meta_tags": {...}
  },
  "result_path": "/outputs/550e8400-e29b-41d4-a716-446655440000.md",
  "download_url": "/api/v1/jobs/550e8400-e29b-41d4-a716-446655440000/download",
  "retry_count": 0,
  "created_at": "2024-05-06T10:00:00Z",
  "updated_at": "2024-05-06T10:00:15Z"
}
```

### Download Markdown
```bash
curl -O http://localhost:8000/api/v1/jobs/{job_id}/download
```

### List Jobs
```bash
curl "http://localhost:8000/api/v1/jobs?skip=0&limit=10"
```

## Project Structure

```
web-scraping-service-assignment/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── config.py            # Environment configuration
│   │   ├── database.py          # SQLAlchemy setup
│   │   ├── models/
│   │   │   └── job.py           # Job ORM model
│   │   ├── schemas/
│   │   │   └── job.py           # Pydantic schemas
│   │   ├── api/
│   │   │   └── v1/
│   │   │       └── jobs.py      # Job endpoints
│   │   ├── services/
│   │   │   ├── scraper.py       # BeautifulSoup + Playwright
│   │   │   └── markdown.py      # Markdown generation
│   │   └── worker/
│   │       ├── celery_app.py    # Celery configuration
│   │       └── tasks.py         # Scraping task with retry logic
│   ├── requirements.txt
│   ├── Dockerfile
│   └── alembic/                 # Database migrations
├── frontend/
│   ├── app/
│   │   ├── page.tsx             # Main page with state machine
│   │   ├── layout.tsx           # Root layout
│   │   ├── globals.css          # Global styles
│   │   └── components/
│   │       ├── UrlForm.tsx      # URL input form
│   │       ├── JobStatus.tsx    # Status polling
│   │       └── ResultPreview.tsx # Result display
│   ├── lib/
│   │   └── api.ts               # API client
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.js
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## Development Workflow

### Running Tests (Backend)

```bash
cd backend
pytest tests/ -v
```

### Building Images

```bash
docker-compose build
```

### Viewing Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f frontend
```

### Stopping Services

```bash
docker-compose down

# Remove volumes (cleans database)
docker-compose down -v
```

## Performance Considerations

- **Static Page Optimization**: Scraper tries fast HTTP path first, falls back to Playwright for JS-heavy sites
- **Connection Pooling**: PostgreSQL pool size=10, max_overflow=20
- **Task Prefetching**: Worker prefetch_multiplier=1 prevents task hoarding
- **Memory Management**: Worker recycled after 100 tasks to prevent memory leaks
- **Result Expiry**: Task results expire after 1 hour in Redis

## Troubleshooting

### Worker not starting
```bash
# Check Redis connection
docker-compose logs worker
# Verify REDIS_URL in .env
```

### Database connection errors
```bash
# Check PostgreSQL is running
docker-compose logs postgres
# Verify DATABASE_URL in .env
```

### Scraping timeouts
- Increase `SCRAPE_TIMEOUT` in `.env`
- Check target website availability
- Look for network issues in worker logs

### Frontend API connection issues
- Verify `NEXT_PUBLIC_API_URL` matches API endpoint
- Check CORS settings in `backend/app/main.py`
- Ensure API container is healthy: `docker-compose ps`

## Production Deployment

For production:

1. Use environment-specific `.env` files
2. Enable HTTPS for frontend and API
3. Set up database backups
4. Configure Redis persistence
5. Use managed PostgreSQL/Redis services
6. Set up monitoring and alerting
7. Configure log aggregation
8. Use a reverse proxy (nginx/caddy)
9. Enable rate limiting on API
10. Set up SSL certificates

## License

MIT
