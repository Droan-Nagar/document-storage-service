from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    status,
    Depends,
    BackgroundTasks,
)
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.db.session import get_db
from app.models.schemas import (
    UploadResponse,
    StatusResponse as StatusResponse,
    DocumentStatus,
    document_to_status_response,
)
from app.repositories.document_repository import DocumentRepository
from app.services.upload_service import UploadService
from app.config.settings import get_settings


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

settings = get_settings()
upload_service = UploadService()

@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    company_id: str = Form(...),
    document_type: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a compliance document.

    Flow:
    1️⃣ Validate file
    2️⃣ Store metadata (PENDING)
    3️⃣ Trigger background upload
    4️⃣ Return document_id immediately
    """
    # ---------------- Validate File Type ----------------
    if file.content_type not in settings.allowed_file_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {file.content_type}",
        )

    # ---------------- Read File ----------------
    file_bytes = await file.read()
    file_size_mb = len(file_bytes) / (1024 * 1024)

    if file_size_mb > settings.max_file_size_mb:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds allowed limit ({settings.max_file_size_mb}MB)",
        )

    # ---------------- Create DB Record ----------------
    repo = DocumentRepository(db)

    try:
        document = await repo.create(
            company_id=company_id,
            file_name=file.filename,
            document_type=document_type,
            s3_bucket=settings.s3_bucket_name,
            s3_path="",  # will be set after upload
            file_size=len(file_bytes),
            checksum="pending",
        )
    except Exception as e:
        logger.error("Failed to create document record", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to create document record",
        )

    logger.info(f"Document {document.id} created. Queuing background upload")

    # ---------------- Trigger Background Upload ----------------
    await db.commit()
    await db.refresh(document)
    background_tasks.add_task(
        upload_service.process_upload,
        document_id=str(document.id),
        file_bytes=file_bytes,
    )

    return UploadResponse(
        document_id=str(document.id),
        status=DocumentStatus.PENDING,
        message="Document accepted and queued for processing",
    )


# ============================================================================
# Get document status
# ============================================================================
@router.get("/status", response_model=StatusResponse)
async def get_status_by_query(
    document_id: str,
    db: AsyncSession = Depends(get_db)
):
    repo = DocumentRepository(db)
    document = await repo.get_by_id(document_id)

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return document_to_status_response(document)


# ============================================================================
# List documents
# ============================================================================
@router.get(
    "",
    response_model=list[StatusResponse],
)
async def list_documents(
    company_id: str,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """
    List uploaded documents.
    Optionally filter by company.
    """

    repo = DocumentRepository(db)

    if company_id:
        documents = await repo.get_by_company(company_id, limit, offset)
    else:
        documents = await repo.get_recent(limit, offset)

    return [document_to_status_response(doc) for doc in documents]
