from pydantic import BaseModel, HttpUrl
from typing import Optional, List, Any
from datetime import datetime
from uuid import UUID
from app.models.job import JobStatus


class JobCreate(BaseModel):
    url: HttpUrl
    # Optional: POST the result here on completion (in addition to polling,
    # which always remains available). See API_INTEGRATION_GUIDE.md for the
    # payload shape and signature verification.
    callback_url: Optional[HttpUrl] = None


class JobResponse(BaseModel):
    id: UUID
    url: str
    status: JobStatus
    retry_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobDetailResponse(JobResponse):
    result_path: Optional[str] = None
    error: Optional[str] = None


class JobResultResponse(BaseModel):
    id: UUID
    url: str
    status: JobStatus
    scraped_data: Optional[Any] = None
    result_path: Optional[str] = None
    download_url: Optional[str] = None
    error: Optional[str] = None
    retry_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobListResponse(BaseModel):
    jobs: List[JobResponse]
    total: int