from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime

from app.models.document import Document
from app.models.enums import DocumentStatusEnum


class DocumentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        company_id: str,
        file_name: str,
        document_type: str,
        s3_bucket: str,
        s3_path: str,
        file_size: int,
        checksum: str,
    ) -> Document:
        """Create a new document record"""
        document = Document(
            company_id=company_id,
            file_name=file_name,
            document_type=document_type,
            s3_bucket=s3_bucket,
            s3_path=s3_path,
            file_size=file_size,
            checksum=checksum,
            status=DocumentStatusEnum.PENDING,
        )
        self.db.add(document)
        await self.db.flush()
        return document

    async def get_by_id(self, document_id: str) -> Optional[Document]:
        """Retrieve document by ID"""
        result = await self.db.execute(
            select(Document).where(Document.id == document_id)
        )
        return result.scalar_one_or_none()

    async def update_status(self, document_id: str, status: DocumentStatusEnum):
        """Update document status"""
        await self.db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=status,
                updated_at=datetime.utcnow()
            )
        )

    async def mark_uploaded_success(
        self,
        document_id: str,
        s3_path: str,
        s3_bucket: str,
    ):
        """Mark document as successfully uploaded"""
        await self.db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=DocumentStatusEnum.STORED,
                s3_path=s3_path,
                s3_bucket=s3_bucket,
                uploaded_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                last_error=None
            )
        )

    async def mark_failed(self, document_id: str, error_message: str):
        """Mark document upload as failed"""
        await self.db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=DocumentStatusEnum.FAILED,
                last_error=error_message,
                retry_count=Document.retry_count + 1,
                updated_at=datetime.utcnow(),
            )
        )

    async def get_recent(self, limit: int = 50, offset: int = 0) -> List[Document]:
        """Get recent documents"""
        result = await self.db.execute(
            select(Document)
            .order_by(Document.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return result.scalars().all()

    async def get_by_company(
        self,
        company_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Document]:
        """Get documents by company"""
        result = await self.db.execute(
            select(Document)
            .where(Document.company_id == company_id)
            .order_by(Document.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return result.scalars().all()