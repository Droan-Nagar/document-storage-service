import aioboto3
from botocore.exceptions import ClientError
from typing import Optional, Dict
from datetime import datetime
import logging
import hashlib
import base64

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class S3Service:
    """Async service for AWS S3 operations"""

    def __init__(self):
        self.bucket_name = settings.s3_bucket_name
        self.session = aioboto3.Session(
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            region_name=settings.aws_default_region,
        )

    def generate_s3_path(
        self,
        company_id: str,
        document_type: str,
        document_id: str,
        version: int,
        extension: str
    ) -> str:
        """
        Generate organized S3 path structure
        Format: {company_id}/{document_type}/{year}/{month}/{document_id}_v{version}.{extension}
        """
        now = datetime.utcnow()
        year = now.strftime("%Y")
        month = now.strftime("%m")

        filename = f"{document_id}_v{version}.{extension}"
        return f"{company_id}/{document_type}/{year}/{month}/{filename}"

    def calculate_checksum(self, file_data: bytes) -> tuple[str, str]:
        """
        Calculate SHA-256 checksum in both hex and base64 formats
        
        Returns:
            tuple: (hex_checksum, base64_checksum)
                - hex_checksum: For database storage
                - base64_checksum: For S3 ChecksumSHA256 header
        """
        sha256_hash = hashlib.sha256(file_data)
        
        # Hex format for database
        checksum_hex = sha256_hash.hexdigest()
        
        # Base64 format for S3 (recalculate to get digest)
        checksum_base64 = base64.b64encode(
            hashlib.sha256(file_data).digest()
        ).decode('utf-8')
        
        return checksum_hex, checksum_base64

    async def upload_file(
        self,
        file_data: bytes,
        s3_path: str,
        content_type: str,
        checksum_hex: str,
        metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Upload file to S3 with encryption and checksum validation
        
        Args:
            file_data: Raw file bytes
            s3_path: Full S3 key path
            content_type: MIME type of the file
            checksum_hex: SHA-256 checksum in hex format (for metadata)
            metadata: Optional custom metadata
            
        Returns:
            str: S3 URI
            
        Raises:
            ClientError: If S3 upload fails
        """
        # Prepare metadata
        s3_metadata = metadata or {}
        s3_metadata["checksum"] = checksum_hex
        s3_metadata["uploaded_at"] = datetime.utcnow().isoformat()
        
        # Calculate base64 checksum for S3 validation
        _, checksum_base64 = self.calculate_checksum(file_data)

        try:
            async with self.session.client('s3') as s3_client:
                await s3_client.put_object(
                    Bucket=self.bucket_name,
                    Key=s3_path,
                    Body=file_data,
                    ContentType=content_type,
                    ServerSideEncryption="aws:kms",
                    SSEKMSKeyId=settings.s3_kms_key_id,
                    Metadata=s3_metadata,
                    ChecksumSHA256=checksum_base64,
                )
            
            s3_uri = f"s3://{self.bucket_name}/{s3_path}"
            logger.info(f"Successfully uploaded file → {s3_uri}")
            return s3_uri
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            error_message = e.response.get('Error', {}).get('Message', str(e))
            logger.error(
                f"S3 upload failed for {s3_path}: [{error_code}] {error_message}"
            )
            raise

    async def download_file(self, s3_path: str) -> bytes:
        """
        Download file from S3
        
        Args:
            s3_path: Full S3 key path
            
        Returns:
            bytes: File content
            
        Raises:
            ClientError: If download fails
        """
        try:
            async with self.session.client('s3') as s3_client:
                response = await s3_client.get_object(
                    Bucket=self.bucket_name,
                    Key=s3_path
                )
                async with response['Body'] as stream:
                    file_data = await stream.read()
                
            logger.info(f"Successfully downloaded file → {s3_path}")
            return file_data
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            logger.error(f"S3 download failed for {s3_path}: {error_code}")
            raise

    async def generate_presigned_url(
        self, 
        s3_path: str, 
        expiration: int = 3600
    ) -> str:
        """
        Generate a presigned URL for temporary file access
        
        Args:
            s3_path: Full S3 key path
            expiration: URL expiration time in seconds (default: 1 hour)
            
        Returns:
            str: Presigned URL
        """
        try:
            async with self.session.client('s3') as s3_client:
                url = await s3_client.generate_presigned_url(
                    'get_object',
                    Params={
                        'Bucket': self.bucket_name,
                        'Key': s3_path
                    },
                    ExpiresIn=expiration
                )
            logger.info(f"Generated presigned URL for {s3_path} (expires in {expiration}s)")
            return url
            
        except ClientError as e:
            logger.error(f"Failed to generate presigned URL for {s3_path}: {str(e)}")
            raise

    async def delete_file(self, s3_path: str) -> bool:
        """
        Delete file from S3
        
        Args:
            s3_path: Full S3 key path
            
        Returns:
            bool: True if deleted successfully
        """
        try:
            async with self.session.client('s3') as s3_client:
                await s3_client.delete_object(
                    Bucket=self.bucket_name,
                    Key=s3_path
                )
            logger.info(f"Deleted file → {s3_path}")
            return True
            
        except ClientError as e:
            logger.error(f"S3 delete failed for {s3_path}: {str(e)}")
            return False

    async def file_exists(self, s3_path: str) -> bool:
        """
        Check if file exists in S3
        
        Args:
            s3_path: Full S3 key path
            
        Returns:
            bool: True if file exists
        """
        try:
            async with self.session.client('s3') as s3_client:
                await s3_client.head_object(
                    Bucket=self.bucket_name,
                    Key=s3_path
                )
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            logger.error(f"Error checking file existence for {s3_path}: {str(e)}")
            raise

    async def check_bucket_exists(self) -> bool:
        """Check if S3 bucket exists"""
        try:
            async with self.session.client('s3') as s3_client:
                await s3_client.head_bucket(Bucket=self.bucket_name)
            return True
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            if error_code == '404':
                return False
            logger.error(f"Error checking bucket existence: {error_code}")
            raise

    async def create_bucket_if_not_exists(self) -> None:
        """Create S3 bucket if it doesn't exist"""
        bucket_exists = await self.check_bucket_exists()
        if not bucket_exists:
            try:
                async with self.session.client('s3') as s3_client:
                    # Handle us-east-1 special case (no LocationConstraint needed)
                    if settings.aws_default_region == "us-east-1":
                        await s3_client.create_bucket(Bucket=self.bucket_name)
                    else:
                        await s3_client.create_bucket(
                            Bucket=self.bucket_name,
                            CreateBucketConfiguration={
                                "LocationConstraint": settings.aws_default_region
                            },
                        )
                    
                    # Enable versioning for compliance
                    await s3_client.put_bucket_versioning(
                        Bucket=self.bucket_name,
                        VersioningConfiguration={'Status': 'Enabled'}
                    )
                    
                    # Block public access
                    await s3_client.put_public_access_block(
                        Bucket=self.bucket_name,
                        PublicAccessBlockConfiguration={
                            'BlockPublicAcls': True,
                            'IgnorePublicAcls': True,
                            'BlockPublicPolicy': True,
                            'RestrictPublicBuckets': True
                        }
                    )
                    
                    # Enable default encryption
                    await s3_client.put_bucket_encryption(
                        Bucket=self.bucket_name,
                        ServerSideEncryptionConfiguration={
                            'Rules': [
                                {
                                    'ApplyServerSideEncryptionByDefault': {
                                        'SSEAlgorithm': 'aws:kms',
                                        'KMSMasterKeyID': settings.s3_kms_key_id
                                    },
                                    'BucketKeyEnabled': True
                                }
                            ]
                        }
                    )
                
                logger.info(f"Created S3 bucket with security settings: {self.bucket_name}")
                
            except ClientError as e:
                error_code = e.response.get('Error', {}).get('Code', 'Unknown')
                logger.error(f"Failed to create bucket: [{error_code}] {str(e)}")
                raise

    async def get_bucket_lifecycle_policy(self) -> Optional[dict]:
        """Get current lifecycle policy for the bucket"""
        try:
            async with self.session.client('s3') as s3_client:
                response = await s3_client.get_bucket_lifecycle_configuration(
                    Bucket=self.bucket_name
                )
            return response.get('Rules', [])
        except ClientError as e:
            if e.response['Error']['Code'] == 'NoSuchLifecycleConfiguration':
                return None
            logger.error(f"Error getting lifecycle policy: {str(e)}")
            raise

    async def set_lifecycle_policy(
        self, 
        archive_days: int = 90,
        delete_days: int = 2555  # ~7 years for compliance
    ) -> None:
        """
        Set lifecycle policy for automatic archival and deletion
        
        Args:
            archive_days: Days until transition to Glacier (default: 90)
            delete_days: Days until permanent deletion (default: 2555 / ~7 years)
        """
        try:
            async with self.session.client('s3') as s3_client:
                await s3_client.put_bucket_lifecycle_configuration(
                    Bucket=self.bucket_name,
                    LifecycleConfiguration={
                        'Rules': [
                            {
                                'Id': 'archive-old-documents',
                                'Status': 'Enabled',
                                'Filter': {'Prefix': ''},
                                'Transitions': [
                                    {
                                        'Days': archive_days,
                                        'StorageClass': 'GLACIER'
                                    }
                                ],
                                'Expiration': {
                                    'Days': delete_days
                                }
                            }
                        ]
                    }
                )
            logger.info(
                f"Set lifecycle policy: Archive after {archive_days} days, "
                f"Delete after {delete_days} days"
            )
        except ClientError as e:
            logger.error(f"Failed to set lifecycle policy: {str(e)}")
            raise


# Singleton instance
_s3_service_instance = None


def get_s3_service() -> S3Service:
    """Get singleton S3 service instance"""
    global _s3_service_instance
    if _s3_service_instance is None:
        _s3_service_instance = S3Service()
    return _s3_service_instance