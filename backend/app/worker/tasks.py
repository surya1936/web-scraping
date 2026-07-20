import logging
import asyncio
from uuid import UUID
from celery import Task
from app.worker.celery_app import celery_app
from app.config import get_settings
from app.database import SessionLocal
from app.models.job import Job, JobStatus
from app.services.scraper import ScraperService, ScraperException
from app.services.markdown import MarkdownService
from app.worker.webhook import deliver_webhook

settings = get_settings()
logger = logging.getLogger(__name__)


class ScrapingTask(Task):
    autoretry_for = (Exception,)
    retry_kwargs = {"max_retries": settings.MAX_RETRIES}
    retry_backoff = True
    retry_backoff_max = 600
    retry_jitter = True
    default_retry_delay = 5

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        job_id = args[0]
        logger.warning(
            f"Retrying task for job {job_id}. "
            f"Attempt: {self.request.retries}/{settings.MAX_RETRIES}"
        )

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        job_id = args[0]
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.id == UUID(job_id)).first()
            if job:
                job.status = JobStatus.FAILED
                job.error = str(exc)[:1024]
                job.retry_count = settings.MAX_RETRIES
                db.commit()
                logger.error(f"Task permanently failed for job {job_id}: {str(exc)}")
                if job.callback_url:
                    deliver_webhook.delay(job_id)
        except Exception as db_exc:
            logger.error(f"Failed to update job status on failure: {db_exc}")
            db.rollback()
        finally:
            db.close()

    def on_success(self, retval, task_id, args, kwargs):
        job_id = args[0]
        logger.info(f"Task completed successfully for job {job_id}")
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.id == UUID(job_id)).first()
            if job and job.callback_url:
                deliver_webhook.delay(job_id)
        finally:
            db.close()


@celery_app.task(base=ScrapingTask, bind=True)
def scrape_url(self, job_id: str, url: str) -> dict:
    db = SessionLocal()
    try:
        # Fetch job
        job = db.query(Job).filter(Job.id == UUID(job_id)).first()
        if not job:
            raise ValueError(f"Job {job_id} not found in database")

        # Mark in progress
        job.status = JobStatus.IN_PROGRESS
        job.retry_count = self.request.retries
        db.commit()
        logger.info(f"Starting scrape for job {job_id}: {url}")

        # Scrape
        scraper = ScraperService()
        scraped_data = asyncio.run(scraper.scrape_url(url))
        scraped_data["url"] = url

        # Save markdown
        markdown_service = MarkdownService()
        result_path = markdown_service.save_scraped_data(job_id, scraped_data)

        # Update job with full result
        job.status = JobStatus.COMPLETED
        job.result_path = result_path
        job.scraped_data = scraped_data
        job.error = None
        db.commit()

        logger.info(f"Completed scrape for job {job_id}")
        return {
            "job_id": job_id,
            "status": "completed",
            "result_path": result_path
        }

    except ScraperException as e:
        logger.error(f"Scraper error for job {job_id}: {str(e)}")
        raise

    except Exception as e:
        logger.error(f"Unexpected error for job {job_id}: {str(e)}")
        raise

    finally:
        db.close()