import hashlib
import hmac
import json
import logging
from uuid import UUID

import httpx
from celery import Task

from app.worker.celery_app import celery_app
from app.config import get_settings
from app.database import SessionLocal
from app.models.job import Job, JobStatus
from app.services.url_safety import validate_public_url, UnsafeUrlError

settings = get_settings()
logger = logging.getLogger(__name__)

WEBHOOK_TIMEOUT = 10  # seconds — keep short, this must not block worker capacity


class WebhookTask(Task):
    autoretry_for = (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError)
    retry_kwargs = {"max_retries": 3}
    retry_backoff = True
    retry_backoff_max = 300
    retry_jitter = True
    default_retry_delay = 5


@celery_app.task(base=WebhookTask, bind=True)
def deliver_webhook(self, job_id: str) -> None:
    """Best-effort delivery of a job's result to its callback_url. Polling
    (GET /jobs/{id}/result) is always the source of truth — this is a
    convenience push on top of it, not a replacement. Exhausted retries are
    logged and recorded on the job; they do not affect the job's own
    status, which was already finalized by the scrape task."""
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == UUID(job_id)).first()
        if not job or not job.callback_url:
            return

        # Re-validate right before sending: closes the same DNS-rebinding
        # window the scraper itself guards against, since this is also a
        # server-initiated fetch to a caller-supplied URL.
        try:
            validate_public_url(job.callback_url)
        except UnsafeUrlError as e:
            job.callback_last_error = f"callback_url no longer valid: {e}"[:512]
            db.commit()
            logger.warning(f"Refusing webhook delivery for job {job_id}: {e}")
            return

        payload = {
            "event": "job.completed" if job.status == JobStatus.COMPLETED else "job.failed",
            "job_id": str(job.id),
            "url": job.url,
            "status": job.status.value,
            "scraped_data": job.scraped_data if job.status == JobStatus.COMPLETED else None,
            "error": job.error,
            "completed_at": job.updated_at.isoformat(),
        }
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")

        signing_key = settings.keys_by_client.get(job.client_name) if job.client_name else None
        headers = {"Content-Type": "application/json"}
        if signing_key:
            signature = hmac.new(signing_key.encode("utf-8"), body, hashlib.sha256).hexdigest()
            headers["X-Webhook-Signature"] = f"sha256={signature}"

        try:
            response = httpx.post(
                job.callback_url, content=body, headers=headers, timeout=WEBHOOK_TIMEOUT
            )
            response.raise_for_status()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
            job.callback_last_error = str(e)[:512]
            db.commit()
            raise

        job.callback_delivered = True
        job.callback_last_error = None
        db.commit()
        logger.info(f"Delivered webhook for job {job_id} to {job.callback_url}")

    finally:
        db.close()
