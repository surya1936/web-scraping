# Web Scraping API — Integration Guide

This is the document to hand to any team integrating with this service. It
covers everything needed to call the API server-to-server: auth, endpoints,
error handling, rate limits, webhooks, and the URL restrictions the service
enforces.

If anything here doesn't match what you observe, trust the observed
behavior and tell us — this doc can drift, the API is the source of truth.

## Base URL

```
https://<API_DOMAIN>          e.g. https://api.yourdomain.com
```

This is a separate host from the product's own web UI domain. It's meant
for server-to-server calls only — don't call it from browser JavaScript
(there's no CORS allowlist for it, and your API key would be exposed to
every visitor if you did).

## Authentication

Every request needs your API key in a header:

```
X-API-Key: <your key>
```

You'll receive a key (and this doc) when you're onboarded. Missing or
invalid keys get:
```
HTTP 401
{"detail": "Missing or invalid API key"}
```
`GET /health` is the only endpoint that doesn't require a key (for uptime
checks).

**Isolation**: jobs you create are only visible to you. Requesting a job
ID that belongs to another product returns `404`, identical to a
nonexistent ID — this is intentional, not a bug, so job IDs can't be used
to probe what other integrations exist.

## Endpoints

All under `/api/v1`.

### `POST /jobs` — submit a URL to scrape

Request:
```json
{
  "url": "https://example.com/page",
  "callback_url": "https://your-service.example/webhooks/scrape-complete"
}
```
`callback_url` is optional — see [Webhooks](#webhooks-optional) below. Omit
it to rely purely on polling.

Response (`201`):
```json
{
  "id": "970f6e98-5880-4c88-9446-c4fd8036b36a",
  "url": "https://example.com/page",
  "status": "pending",
  "retry_count": 0,
  "created_at": "2026-07-24T05:01:11.895645Z",
  "updated_at": "2026-07-24T05:01:11.895649Z"
}
```

### `GET /jobs/{id}` — check status

```json
{
  "id": "970f6e98-...",
  "url": "https://example.com/page",
  "status": "completed",
  "retry_count": 0,
  "created_at": "...",
  "updated_at": "...",
  "result_path": "/outputs/970f6e98-....md",
  "error": null
}
```
`status` is one of `pending`, `in_progress`, `completed`, `failed`.

### `GET /jobs/{id}/result` — get the scraped content

Only meaningful once `status` is `completed` (or `failed`, to get the
error). Shape varies by status:

**Completed:**
```json
{
  "id": "970f6e98-...",
  "url": "https://example.com/page",
  "status": "completed",
  "scraped_data": {
    "title": "Example Page",
    "text": "...",
    "images": [{"url": "...", "alt": "..."}],
    "links": [{"url": "...", "text": "..."}],
    "meta_tags": {"description": "..."},
    "scraped_at": "2026-07-24T05:01:12.05Z"
  },
  "result_path": "/outputs/970f6e98-....md",
  "download_url": "/api/v1/jobs/970f6e98-.../download",
  "error": null,
  "retry_count": 0,
  "created_at": "...",
  "updated_at": "..."
}
```

**Failed:**
```json
{
  "id": "970f6e98-...",
  "url": "https://example.com/page",
  "status": "failed",
  "error": "Failed to scrape https://example.com/page: ...",
  "retry_count": 3,
  "created_at": "...",
  "updated_at": "..."
}
```

**Still pending/in_progress:** same shape as `GET /jobs/{id}`.

### `GET /jobs/{id}/download` — the scraped content as a markdown file

Returns `text/markdown` with `Content-Disposition: attachment`. `400` if
the job isn't completed yet.

### `GET /jobs` — list your own jobs

Query params: `skip` (default `0`), `limit` (default `10`, max `100`).
```json
{"jobs": [ { /* JobResponse shape, same as POST /jobs */ } ], "total": 42}
```
Only returns jobs your key created.

## Errors

Two different shapes, both standard FastAPI output — don't assume one and
crash on the other:

**Application errors** (400/401/404/429/500):
```json
{"detail": "human-readable message"}
```

**Request validation errors** (422 — e.g. `url` isn't a valid URL):
```json
{
  "detail": [
    {
      "type": "url_scheme",
      "loc": ["body", "url"],
      "msg": "URL scheme should be 'http' or 'https'",
      "input": "ftp://example.com"
    }
  ]
}
```

| Status | Meaning |
|---|---|
| 200 / 201 | success |
| 400 | bad request — most often a URL the SSRF policy rejected, see below |
| 401 | missing/invalid `X-API-Key` |
| 404 | job not found (including: exists, but belongs to another client) |
| 422 | request body failed schema validation |
| 429 | rate limited — see below |
| 500 | server-side failure; retry with backoff, and if it persists, send us the `X-Request-ID` from the response |

Every response carries an `X-Request-ID` header. If you need to report an
issue, include that value — it's the fastest way for us to find the exact
request in our logs.

## Rate limits

Default: **10 job submissions per minute**, per API key (not per IP —
your usage is independent of every other integration). Only `POST /jobs`
is limited.

Over the limit:
```
HTTP 429
Retry-After: <seconds>
```
Respect `Retry-After` rather than retrying immediately.

Not yet supported: per-client custom limits (everyone currently shares the
same ceiling). If the default doesn't fit your volume, ask us — it's a
config change on our side, not something you can self-serve yet.

## URL restrictions (SSRF protection)

`url` and `callback_url` are both server-initiated fetches, so both go
through the same checks. Rejected with `400` before any network call:

- Scheme must be `http` or `https` (no `file://`, `ftp://`, etc.)
- Hostname must resolve to a public, routable IP — no loopback
  (`127.0.0.1`), private ranges (`10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16`), link-local (`169.254.0.0/16`, including the
  `169.254.169.254` cloud metadata endpoint), or unresolvable hosts
- A fixed set of ports is always blocked regardless of host (22, 25, 3306,
  5432, 6379, 9200, 11211, 27017 — SSH/SMTP/DB/cache ports, never
  legitimate scrape or webhook targets)

If you're testing against `localhost` or an internal service, it will be
rejected — this isn't a bug, it's the point.

## Webhooks (optional)

Set `callback_url` on job creation to get a push notification when the job
finishes, instead of (or in addition to) polling. **Treat this as
best-effort, not guaranteed delivery** — always be able to reconcile via
`GET /jobs/{id}/result` as the source of truth. We retry failed deliveries
3 times with backoff, then give up silently on our side (the job itself is
unaffected; only the push notification is dropped).

### Payload

`POST` to your `callback_url`, `Content-Type: application/json`:
```json
{
  "event": "job.completed",
  "job_id": "970f6e98-...",
  "url": "https://example.com/page",
  "status": "completed",
  "scraped_data": { /* same shape as GET /jobs/{id}/result */ },
  "error": null,
  "completed_at": "2026-07-24T05:01:12.05Z"
}
```
`event` is `job.completed` or `job.failed`. On failure, `scraped_data` is
`null` and `error` is populated instead.

### Signature verification

Every webhook request includes:
```
X-Webhook-Signature: sha256=<hex-encoded HMAC-SHA256>
```
computed over the exact raw request body, using **your API key as the
signing secret** (no separate webhook secret to manage — you already hold
this privately). Verify it before trusting the payload:

```python
import hashlib
import hmac

def verify_signature(raw_body: bytes, signature_header: str, api_key: str) -> bool:
    expected = hmac.new(api_key.encode(), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.removeprefix("sha256=")
    return hmac.compare_digest(expected, provided)
```
```javascript
const crypto = require("crypto");

function verifySignature(rawBody, signatureHeader, apiKey) {
  const expected = crypto.createHmac("sha256", apiKey).update(rawBody).digest("hex");
  const provided = signatureHeader.replace(/^sha256=/, "");
  return crypto.timingSafeEqual(Buffer.from(expected), Buffer.from(provided));
}
```
Use the *raw* request body (bytes before JSON parsing) — signing a
re-serialized copy can produce a different byte sequence and fail
verification even though the content is "the same."

Your `callback_url` is itself subject to the [URL restrictions](#url-restrictions-ssrf-protection)
above and gets re-validated immediately before each delivery attempt.

## Versioning

The API is path-versioned (`/api/v1`). Breaking changes will ship as a new
`/api/v2` rather than altering `/api/v1` in place; we'll tell you before
`/api/v1` is deprecated, with a migration window. Additive, backward
-compatible changes (new optional fields, new endpoints) may appear on
`/api/v1` without notice.

## Support

Include the `X-Request-ID` response header with any bug report — it lets
us find the exact request immediately instead of searching by timestamp.
