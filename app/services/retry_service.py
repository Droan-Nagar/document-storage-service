from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)
from botocore.exceptions import ClientError
import logging

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

def is_retryable_error(exception: Exception) -> bool:
    """
    Determine if error is transient and should be retried
    
    Retryable errors:
    - Network timeouts
    - S3 throttling (503 SlowDown)
    - Temporary service unavailability
    
    Non-retryable errors:
    - Invalid credentials (403)
    - Bucket not found (404)
    - Invalid request (400)
    """
    if isinstance(exception, ClientError):
        error_code = exception.response['Error']['Code']
        
        # Transient errors - should retry
        retryable_codes = [
            'RequestTimeout',
            'SlowDown',
            'ServiceUnavailable',
            'InternalError',
            '503'
        ]
        
        return error_code in retryable_codes
    
    # Retry on network-related exceptions
    if isinstance(exception, (ConnectionError, TimeoutError)):
        return True
    
    return False


# Decorator for automatic retry with exponential backoff
def retry_on_transient_error(func):
    """
    Decorator that adds retry logic with exponential backoff
    
    Retry behavior:
    - Max 3 attempts
    - Wait 2^n seconds between attempts (2s, 4s, 8s)
    - Only retry on transient errors
    """
    return retry(
        stop=stop_after_attempt(settings.max_retry_attempts),
        wait=wait_exponential(
            multiplier=settings.retry_backoff_base,
            max=settings.retry_max_wait
        ),
        retry=retry_if_exception_type((ClientError, ConnectionError, TimeoutError)),
        before=lambda retry_state: logger.info(
            f"Retry attempt {retry_state.attempt_number} for {func.__name__}"
        ),
        reraise=True
    )(func)