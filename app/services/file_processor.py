import hashlib
import gzip
import io
import os
from typing import Tuple

class FileProcessor:
    """Service for file processing operations"""
    
    @staticmethod
    def calculate_checksum(file_data: bytes) -> str:
        """
        Calculate SHA-256 checksum of file
        
        Args:
            file_data: Binary file content
        
        Returns:
            Hexadecimal checksum string
        """
        sha256_hash = hashlib.sha256()
        sha256_hash.update(file_data)
        return sha256_hash.hexdigest()
    
    @staticmethod
    def compress_file(file_data: bytes, threshold_mb: float = 5.0) -> Tuple[bytes, bool]:
        """
        Compress file if size exceeds threshold
        
        Args:
            file_data: Binary file content
            threshold_mb: Compression threshold in MB
        
        Returns:
            Tuple of (processed_data, was_compressed)
        """
        file_size_mb = len(file_data) / (1024 * 1024)
        
        # Only compress if above threshold
        if file_size_mb <= threshold_mb:
            return file_data, False
        
        # Compress using gzip
        compressed = io.BytesIO()
        with gzip.GzipFile(fileobj=compressed, mode='wb', compresslevel=6) as gz:
            gz.write(file_data)
        
        compressed_data = compressed.getvalue()
        compressed_size_mb = len(compressed_data) / (1024 * 1024)
        
        # Only use compressed version if it's actually smaller
        if compressed_size_mb < file_size_mb:
            return compressed_data, True
        else:
            return file_data, False
    
    @staticmethod
    def get_file_extension(filename: str) -> str:
        """
        Extract file extension from filename
        
        Args:
            filename: Original filename
        
        Returns:
            File extension without dot (e.g., 'pdf', 'docx')
        """
        _, ext = os.path.splitext(filename)
        return ext.lstrip('.')