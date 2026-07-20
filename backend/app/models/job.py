from sqlalchemy import Column, String, DateTime, Enum as SQLEnum, Integer, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid
import enum
from app.database import Base


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url = Column(String(2048), nullable=False, index=True)
    status = Column(
    SQLEnum(
        JobStatus,
        values_callable=lambda x: [e.value for e in x]
    ),
    default=JobStatus.PENDING,
    nullable=False,
    index=True
)
    result_path = Column(String(2048), nullable=True)
    error = Column(String(1024), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    scraped_data = Column(JSON, nullable=True)
    client_name = Column(String(255), nullable=True, index=True)
    callback_url = Column(String(2048), nullable=True)
    callback_delivered = Column(Boolean, default=False, nullable=False)
    callback_last_error = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Job(id={self.id}, url={self.url}, status={self.status})>"
