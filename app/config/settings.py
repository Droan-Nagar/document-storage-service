from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    app_name: str = "Document Uploader Service"
    app_version: str = "1.0.0"
    environment: str = "production"
    
    # API
    api_v1_prefix: str = "/api/v1"
    max_file_size_mb: int = 50
    compression_threshold_mb: int = 5
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Database
    database_url_sync: str
    database_url_async: str
    database_echo: bool = False
    
    # AWS
    aws_access_key_id: str
    aws_secret_access_key: str
    aws_default_region: str = "us-east-1"
    s3_bucket_name: str
    s3_kms_key_id: str
    
    # Retry
    max_retry_attempts: int = 3
    retry_backoff_base: int = 2
    retry_max_wait: int = 10
    
    # Email
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    notification_email: str = ""
    
    # Allowed file types
    allowed_file_types: list = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ]
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()