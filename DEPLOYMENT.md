# Deployment Runbook (VPS, Docker)

This deploys the scraper behind Caddy (TLS, ports 80/443 only) with two
public hostnames:
- `DOMAIN` (e.g. `scraper.yourdomain.com`) → the frontend UI. Its own
  server-side proxy (`/api/v1/*`) attaches its API key internally — never
  exposed to the browser.
- `API_DOMAIN` (e.g. `api.yourdomain.com`) → the backend API directly, for
  **other products calling server-to-server**. Each gets its own named key
  from `API_CLIENTS`. This is the URL and doc (`API_INTEGRATION_GUIDE.md`)
  you hand to another team integrating with this service.

Postgres/Redis stay internal only, no ports published to the host.

Everything below is run **by you, on the VPS**, over your own SSH session.
Nothing here requires giving anyone your server credentials.

## One-time setup

1. **Point DNS at the VPS**: create A records for **both** `DOMAIN` and
   `API_DOMAIN` (e.g. `scraper.yourdomain.com` and `api.yourdomain.com`)
   pointing at the VPS's public IP. Caddy needs both to resolve before it
   can get their Let's Encrypt certificates.

2. **Firewall**: only SSH, HTTP, and HTTPS should be reachable from the
   internet.
   ```bash
   sudo ufw allow 22/tcp
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw enable
   ```
   Postgres (5432) and Redis (6379) are intentionally *not* opened — they're
   only reachable from other containers on the internal Docker network.

3. **Install Docker + Compose plugin** if not already present (see
   https://docs.docker.com/engine/install/ for your distro).

4. **Clone the repo** onto the VPS and `cd` into it.

5. **Create secrets**:
   ```bash
   cp .env.production.example .env.production
   # Generate strong random values for POSTGRES_PASSWORD and each API client key:
   openssl rand -hex 32
   # Edit .env.production: set DOMAIN, API_DOMAIN, POSTGRES_PASSWORD, and
   # API_CLIENTS (at minimum a "frontend:<key>" entry — copy that same key
   # into FRONTEND_API_KEY too, they must match).
   ```
   `.env.production` is gitignored — it never gets committed, and you never
   need to paste its contents anywhere outside this file.

6. **First deploy**:
   ```bash
   ./deploy.sh
   ```
   This builds the images, brings up Postgres/Redis, waits for them to be
   healthy, runs `alembic upgrade head`, then starts everything else
   (including Caddy, which will request its TLS cert on first boot).

7. **Verify**: visit `https://<your-domain>` — you should see the frontend,
   and submitting a URL should complete a scrape end to end.

## Redeploying after a code change

```bash
git pull   # or however you get new code onto the box
./deploy.sh
```
The script is idempotent — safe to re-run. It rebuilds images, re-runs
migrations (no-op if nothing changed), and restarts services.

## Day-to-day operations

Every manual `docker compose` command against the prod file needs
`--env-file .env.production` (the `env_file:` key inside the compose file
only injects vars into containers — it does **not** feed the `${VAR}`
substitutions in the compose file itself, e.g. `${POSTGRES_PASSWORD}`).
`deploy.sh` already does this for you; for ad-hoc commands, consider:
```bash
alias dc-prod='docker compose --env-file .env.production -f docker-compose.prod.yml'
```

**Logs:**
```bash
dc-prod logs -f api
dc-prod logs -f worker
dc-prod logs -f caddy
```

**Status / health:**
```bash
dc-prod ps
curl -s https://<your-domain>/health
```

**Restart a single service:**
```bash
dc-prod restart worker
```

**Roll back:** check out the previous commit/tag, then run `./deploy.sh`
again. Since migrations are additive-only in this project's history so far,
rolling back code without rolling back the DB schema is safe; if a future
migration is destructive, restore from a Postgres backup instead (below).

## Onboarding / revoking a product's API access

There's no admin UI or database table for this — clients live entirely in
the `API_CLIENTS` env var, so granting or revoking access is an edit +
restart:

```bash
# Add: edit .env.production, append ",acme-corp:<openssl rand -hex 32 output>"
# to the API_CLIENTS line, then:
dc-prod restart api worker

# Revoke: remove that client's "name:key" entry from API_CLIENTS, then:
dc-prod restart api worker
```
Revocation is immediate (no cache, no propagation delay) since every
request re-reads the parsed config. After adding a client, send them
`API_DOMAIN`, their key, and `API_INTEGRATION_GUIDE.md` — nothing else.
Jobs and rate limits are scoped per client automatically; one product can't
see or exhaust another's.

## Backups

Postgres holds all job records; `/outputs` (a named Docker volume,
`outputs_data`) holds the scraped markdown. Back up both.

Example nightly cron for a Postgres dump:
```bash
0 3 * * * docker exec scraper_postgres pg_dump -U scraper_user scraper_db | gzip > /backups/scraper_db_$(date +\%F).sql.gz
```
Keep backups off the VPS itself (sync to object storage or pull them off-box)
so a lost VPS doesn't mean a lost backup.

## Scaling

- **More scrape throughput**: `dc-prod up -d --scale worker=2`.
  Each worker still runs `--concurrency=5`, so 2 workers = 10 concurrent scrapes.
  Watch memory — Playwright/Chromium is the heavy part (each worker is capped
  at 2GB in `docker-compose.prod.yml`; size the VPS accordingly).
- **Bigger box**: the `deploy.resources.limits` in `docker-compose.prod.yml`
  are conservative starting points — raise them if the VPS has headroom.

## What's already handled

- SSRF protection: the scraper refuses to fetch private/loopback/link-local/
  metadata-endpoint IPs, re-checked at submission, at fetch time, and after
  every redirect hop (closes DNS-rebinding gaps).
- Auth: `POST /jobs` (and all `/jobs` routes) require `X-API-Key`, one named
  key per consumer via `API_CLIENTS`; the frontend attaches its own
  server-side so it's never shipped to the browser.
- Tenant isolation: each client only sees jobs it created (list/get/result/
  download all scope to the caller's own `client_name`; cross-client
  requests get a plain 404, not a 403, to avoid confirming a job exists).
- Rate limiting: 10 job submissions/minute per client by default
  (`RATE_LIMIT_CREATE_JOB` in `.env.production`), bucketed independently so
  one product can't exhaust another's quota.
- Webhooks: optional `callback_url` on job creation, HMAC-SHA256 signed
  with the calling client's own key, 3 retries with backoff — best-effort,
  polling remains authoritative.
- Resource caps: per-container memory/CPU limits, Celery
  `--max-tasks-per-child=100` (recycles workers to bound memory leaks),
  30s scrape timeout, 10MB max response size per scraped page.
- TLS: automatic via Caddy + Let's Encrypt.
- No exposed DB/cache: Postgres and Redis are on the internal Docker network
  only.

## What's still on you

- Respect `robots.txt` / target sites' terms of service for any URLs you
  choose to scrape at scale — this service does not currently check
  `robots.txt` automatically.
- If you expect abuse from outside your own frontend, consider adding
  Cloudflare (or similar) in front of Caddy for DDoS protection — a single
  small VPS has no defense against a volumetric attack on its own.
- Rotate individual entries in `API_CLIENTS` and `POSTGRES_PASSWORD`
  periodically and after any suspected exposure (rotating one client's key
  doesn't affect the others — see "Onboarding / revoking" above).
- Per-client custom rate-limit ceilings aren't built yet — everyone shares
  `RATE_LIMIT_CREATE_JOB`, just bucketed independently per client rather
  than globally.
