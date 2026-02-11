import logging
from datetime import datetime
import traceback

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.document_repository import DocumentRepository
from app.services.s3_service import S3Service
from app.services.file_processor import FileProcessor
from app.config.settings import get_settings
from app.db.session import AsyncSessionLocal
from app.models.enums import DocumentStatusEnum


logger = logging.getLogger(__name__)
settings = get_settings()


class UploadService:
    """
    Service responsible for full document upload pipeline.
    """

    def __init__(self):
        self.s3_service = S3Service()
        self.file_processor = FileProcessor()

    async def process_upload(self, document_id: str, file_bytes: bytes):
        """
        Background upload processor.

        Steps:
        1️⃣ Fetch document
        2️⃣ Calculate checksum
        3️⃣ Compress if needed
        4️⃣ Generate S3 path
        5️⃣ Update status → UPLOADING
        6️⃣ Upload to S3
        7️⃣ Update → STORED or FAILED
        """

        async with AsyncSessionLocal() as db:
            repo = DocumentRepository(db)

            try:
                document = await repo.get_by_id(document_id)
                if not document:
                    logger.error(f"[Upload] Document not found: {document_id}")
                    return

                logger.info(f"[Upload] Starting upload for {document_id}")

                # ---------------- Checksum ----------------
                checksum = self.file_processor.calculate_checksum(file_bytes)
                document.checksum = checksum

                # ---------------- Compression ----------------
                processed_data, was_compressed = self.file_processor.compress_file(
                    file_bytes,
                    threshold_mb=settings.compression_threshold_mb
                )

                if was_compressed:
                    document.is_compressed = True
                    document.compressed_size = len(processed_data)
                else:
                    document.is_compressed = False

                # ---------------- S3 Path ----------------
                extension = self.file_processor.get_file_extension(document.file_name)
                if was_compressed:
                    extension = f"{extension}.gz"

                s3_path = self.s3_service.generate_s3_path(
                    company_id=document.company_id,
                    document_type=document.document_type,
                    document_id=str(document.id),
                    version=document.version,
                    extension=extension
                )

                # ---------------- Mark UPLOADING ----------------
                await repo.update_status(
                    document_id=document_id,
                    status=DocumentStatusEnum.UPLOADING
                )
                await db.commit()
                logger.info(f"[Upload] Marked as UPLOADING for {document_id}")

                # ---------------- Upload to S3 (Clean async call) ----------------
                await self.s3_service.upload_file(
                    file_data=processed_data,
                    s3_path=s3_path,
                    checksum_hex=checksum,
                    content_type="application/octet-stream",
                )

                # ---------------- Mark Success ----------------
                await repo.mark_uploaded_success(
                    document_id=document_id,
                    s3_path=s3_path,
                    s3_bucket=settings.s3_bucket_name,
                )
                await db.commit()

                logger.info(f"[Upload] Upload success for {document_id}")

            except Exception as e:
                logger.error(f"[Upload] FAILED for {document_id}: {e}")
                logger.debug(traceback.format_exc())

                try:
                    await repo.mark_failed(
                        document_id=document_id,
                        error_message=str(e),
                    )
                    await db.commit()
                except Exception as commit_error:
                    logger.error(f"[Upload] Failed to mark document as failed: {commit_error}")
                    await db.rollback()