import aiosmtplib
from email.message import EmailMessage
import logging

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class NotificationService:
    """Service for sending notifications"""
    
    @staticmethod
    async def send_failure_notification(
        document_id: str,
        document_type: str,
        company_id: str,
        filename: str,
        error_message: str,
        retry_count: int
    ):
        """
        Send email notification for failed upload
        
        Args:
            document_id: Document UUID
            document_type: Type of document
            company_id: Company identifier
            filename: Original filename
            error_message: Error description
            retry_count: Number of retry attempts
        """
        
        if not settings.smtp_username or not settings.notification_email:
            logger.warning("Email not configured, skipping notification")
            return
        
        try:
            # Create email message
            message = EmailMessage()
            message["From"] = settings.smtp_username
            message["To"] = settings.notification_email
            message["Subject"] = f"Document Upload Failed - {document_id}"
            
            # Email body
            body = f"""
Document Upload Failure Alert

Document ID: {document_id}
Document Type: {document_type}
Company ID: {company_id}
Filename: {filename}

Error: {error_message}

Retry Attempts: {retry_count}

Action Required: Manual investigation needed

This is an automated notification from the Document Uploader Service.
            """
            
            message.set_content(body.strip())
            
            # Send email
            await aiosmtplib.send(
                message,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=settings.smtp_password,
                start_tls=True
            )
            
            logger.info(f"Failure notification sent for document {document_id}")
        
        except Exception as e:
            logger.error(f"Failed to send notification: {str(e)}")