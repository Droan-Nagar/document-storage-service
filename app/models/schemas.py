from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime

# Import the REAL enums from DB layer
from app.models.enums import DocumentStatusEnum as DocumentStatus


# ============================================================================
# Request Schemas
# ============================================================================

class DocumentUploadRequest(BaseModel):
    """Request metadata (file comes separately in multipart)"""
    company_id: str = Field(..., min_length=1, max_length=100)
    document_type: str = Field(..., description="Document category/type")
    metadata: Optional[Dict[str, Any]] = None


# ============================================================================
# Response Schemas
# ============================================================================

class UploadResponse(BaseModel):
    """Returned immediately after upload is accepted"""
    document_id: str
    status: DocumentStatus
    message: str


class StatusResponse(BaseModel):
    """Returned when checking upload status"""
    document_id: str
    status: DocumentStatus
    retry_count: int
    created_at: datetime
    updated_at: datetime

    file_size_mb: float
    is_compressed: bool
    compressed_size_mb: Optional[float]
    checksum: str
    error_message: Optional[str] = None


class DocumentListItem(BaseModel):
    """Minimal record for listing documents"""
    document_id: str
    company_id: str
    document_type: str
    file_name: str
    status: DocumentStatus
    file_size_mb: float
    created_at: datetime


# ============================================================================
# Converter Helper
# ============================================================================

def document_to_status_response(document) -> StatusResponse:
    """
    Convert SQLAlchemy Document model → API response model
    """
    return StatusResponse(
        document_id=str(document.id),
        status=document.status,
        retry_count=document.retry_count,
        created_at=document.created_at,
        updated_at=document.updated_at,
        file_size_mb=document.file_size / (1024 * 1024),
        is_compressed=document.is_compressed,
        compressed_size_mb=(
            (document.compressed_size / (1024 * 1024))
            if document.is_compressed and document.compressed_size
            else None
        ),
        checksum=document.checksum,
        error_message=document.last_error,
    )
