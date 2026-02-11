from enum import Enum

class DocumentStatusEnum(str, Enum):
    """
    Database-level document status enum
    """
    PENDING = "PENDING"
    UPLOADING = "UPLOADING"
    STORED = "STORED"
    FAILED = "FAILED"
    ARCHIVED = "ARCHIVED"
