import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from uuid import UUID
from pathlib import Path

from app.database import get_db
from app.models.job import Job, JobStatus
from app.schemas.job import JobCreate, JobResponse, JobDetailResponse, JobResultResponse, JobListResponse
from app.worker.tasks import scrape_url
from app.services.markdown import MarkdownService
from app.config import get_settings

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger(__name__)
settings = get_settings()
markdown_service = MarkdownService()


@router.post("", response_model=JobResponse, status_code=201)
def create_job(job_create: JobCreate, db: Session = Depends(get_db)):
    try:
        job = Job(url=str(job_create.url))
        db.add(job)
        db.commit()
        db.refresh(job)

        scrape_url.delay(str(job.id), str(job_create.url))
        logger.info(f"Created job {job.id} for URL: {job_create.url}")
        return job
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create job: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=JobListResponse)
def list_jobs(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    try:
        total = db.query(Job).count()
        jobs = db.query(Job).order_by(Job.created_at.desc()).offset(skip).limit(limit).all()
        return {"jobs": jobs, "total": total}
    except Exception as e:
        logger.error(f"Failed to list jobs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve jobs")


@router.get("/{job_id}", response_model=JobDetailResponse)
def get_job(job_id: str, db: Session = Depends(get_db)):
    try:
        job = db.query(Job).filter(Job.id == UUID(job_id)).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get job {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve job")


@router.get("/{job_id}/result", response_model=JobResultResponse)
def get_job_result(job_id: str, db: Session = Depends(get_db)):
    try:
        job = db.query(Job).filter(Job.id == UUID(job_id)).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        if job.status == JobStatus.FAILED:
            return {
                "id": job.id,
                "url": job.url,
                "status": job.status,
                "error": job.error,
                "retry_count": job.retry_count,
                "created_at": job.created_at,
                "updated_at": job.updated_at,
            }

        if job.status != JobStatus.COMPLETED:
            return {
                "id": job.id,
                "url": job.url,
                "status": job.status,
                "retry_count": job.retry_count,
                "created_at": job.created_at,
                "updated_at": job.updated_at,
            }

        download_url = None
        if markdown_service.file_exists(job_id):
            download_url = f"/api/v1/jobs/{job_id}/download"

        return {
            "id": job.id,
            "url": job.url,
            "status": job.status,
            "scraped_data": job.scraped_data,
            "result_path": job.result_path,
            "download_url": download_url,
            "retry_count": job.retry_count,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        }
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get job result {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve result")


@router.get("/{job_id}/download")
def download_result(job_id: str, db: Session = Depends(get_db)):
    try:
        job = db.query(Job).filter(Job.id == UUID(job_id)).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        if job.status != JobStatus.COMPLETED or not job.result_path:
            raise HTTPException(status_code=400, detail="Result not ready for download")

        file_path = Path(job.result_path)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Result file not found on disk")

        return FileResponse(
            path=file_path,
            filename=f"scrape-{job_id}.md",
            media_type="text/markdown"
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to download result {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to download result")