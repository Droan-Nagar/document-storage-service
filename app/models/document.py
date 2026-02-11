import uuid
from sqlalchemy import (
    Column,
    String,
    Integer,
    BigInteger,
    Boolean,
    Text,
    TIMESTAMP,
    Enum as SqlEnum,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func

from app.db.session import Base
from app.models.enums import DocumentStatusEnum


class Document(Base):
    """
    SQLAlchemy model for documents table
    """
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id = Column(String(100), nullable=False)

    # File identification
    file_name = Column(String(255), nullable=False)
    document_type = Column(String(100), nullable=False)
    version = Column(Integer, nullable=False, default=1)

    # S3 storage details
    s3_bucket = Column(String(255), nullable=False)
    s3_path = Column(Text, nullable=False)

    # File metadata
    file_size = Column(BigInteger, nullable=False)  # bytes
    compressed_size = Column(BigInteger)
    is_compressed = Column(Boolean, default=False)
    checksum = Column(String(64), nullable=False)

    # Status tracking
    status = Column(
        SqlEnum(DocumentStatusEnum, name="document_status"),
        nullable=False,
        default=DocumentStatusEnum.PENDING,
    )
    retry_count = Column(Integer, default=0)
    last_error = Column(Text)

    # Timestamps
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(
        TIMESTAMP,
        server_default=func.now(),
        onupdate=func.now(),
    )
    uploaded_at = Column(TIMESTAMP)
    archived_at = Column(TIMESTAMP)
