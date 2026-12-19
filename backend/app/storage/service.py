"""Storage service - File upload and management."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime
from typing import Any, BinaryIO
from uuid import UUID

import boto3
from botocore.exceptions import ClientError

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.storage.models import (
    StoredFile,
    StorageStatus,
    FileType,
)


class StorageError(Exception):
    """Base storage error."""

    def __init__(self, message: str, code: str = "STORAGE_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class FileNotFoundError(StorageError):
    """File not found."""

    def __init__(self, file_id: UUID):
        super().__init__(
            f"File {file_id} not found",
            "FILE_NOT_FOUND",
            {"file_id": str(file_id)},
        )


class StorageService:
    """Service for file storage operations using S3."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self._s3_client = None
        self._bucket = settings.s3_bucket_name

    @property
    def s3_client(self):
        """Lazy-initialized S3 client."""
        if self._s3_client is None and settings.aws_region and settings.aws_access_key_id and settings.aws_secret_access_key:
            self._s3_client = boto3.client(
                "s3",
                region_name=settings.aws_region,
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
            )
        return self._s3_client

    def _guess_file_type(self, content_type: str) -> str:
        """Guess file type from content type."""
        if content_type.startswith("image/"):
            return "image"
        elif content_type.startswith("application/pdf"):
            return "document"
        elif content_type in ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              "application/vnd.ms-excel",
                              "text/csv"):
            return "spreadsheet"
        return "other"

    def _generate_storage_key(self, organization_id: UUID, filename: str) -> str:
        """Generate S3 storage key."""
        import uuid
        unique_id = uuid.uuid4().hex[:8]
        return f"{organization_id}/{datetime.utcnow().strftime('%Y/%m/%d')}/{unique_id}_{filename}"

    async def create_upload_url(
        self,
        organization_id: UUID,
        actor_id: UUID,
        filename: str,
        content_type: str,
        file_size: int,
    ) -> dict:
        """Generate a presigned URL for direct S3 upload."""
        if not self.s3_client:
            raise StorageError("S3 not configured", "S3_NOT_CONFIGURED")

        # Create file record
        file_type = self._guess_file_type(content_type)
        storage_key = self._generate_storage_key(organization_id, filename)

        file_record = StoredFile(
            organization_id=organization_id,
            original_filename=filename,
            content_type=content_type,
            file_size=file_size,
            file_type=file_type,
            storage_key=storage_key,
            bucket_name=self._bucket,
            region=settings.aws_region,
            status=StorageStatus.UPLOADING,
            uploaded_by=actor_id,
        )
        self.session.add(file_record)
        await self.session.flush()

        # Generate presigned URL
        try:
            upload_url = self.s3_client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": storage_key,
                    "ContentType": content_type,
                },
                ExpiresIn=3600,  # 1 hour
            )
        except ClientError as e:
            await self.session.delete(storage_key)
            await self.session.commit()
            raise StorageError(f"Failed to generate upload URL: {e}", "S3_ERROR")

        await self.session.commit()
        await self.session.refresh(storage_key)

        return {
            "file_id": str(storage_key),
            "upload_url": upload_url,
            "storage_key": storage_key,
            "expires_in": 3600,
        }

    async def confirm_upload(
        self,
        organization_id: UUID,
        file_id: UUID,
        actor_id: UUID,
        checksum: str | None = None,
    ) -> StoredFile:
        """Confirm file upload and optionally verify checksum."""
        stmt = select(StoredFile).where(
            StoredFile.id == file_id,
            StoredFile.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        file_record = result.scalar_one_or_none()

        if not file_record:
            raise FileNotFoundError(file_id)

        if file_record.status != StorageStatus.UPLOADING:
            raise StorageError(
                f"File is not in UPLOADING state: {file_record.status.value}",
                "INVALID_STATE",
                {"current_status": file_record.status.value},
            )

        # Verify file exists in S3
        if self.s3_client:
            try:
                response = self.s3_client.head_object(
                    Bucket=self._bucket,
                    Key=file_record.storage_key,
                )
                # Verify size matches
                if response["ContentLength"] != file_record.file_size:
                    raise StorageError(
                        f"File size mismatch: expected {file_record.file_size}, got {response['ContentLength']}",
                        "SIZE_MISMATCH",
                    )

                # Verify checksum if provided
                if checksum:
                    # For large files, we'd need to download and hash
                    # This is a simplified check
                    etag = response.get("ETag", "").strip('"')
                    if etag != checksum:
                        raise StorageError(
                            f"Checksum mismatch: expected {checksum}, got {etag}",
                            "CHECKSUM_MISMATCH",
                        )
            except ClientError as e:
                if e.response["Error"]["Code"] == "404":
                    raise StorageError("File not found in S3", "FILE_NOT_FOUND_IN_S3")
                raise

        # Update file record
        file_record.status = StorageStatus.READY
        file_record.checksum = checksum
        file_record.completed_at = datetime.utcnow()
        file_record.updated_at = datetime.utcnow()

        await self.session.commit()
        await self.session.refresh(file_record)
        return file_record

    async def get_file(
        self,
        organization_id: UUID,
        file_id: UUID,
    ) -> StoredFile | None:
        """Get file metadata by ID."""
        stmt = select(StoredFile).where(
            StoredFile.id == file_id,
            StoredFile.organization_id == organization_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def generate_download_url(
        self,
        organization_id: UUID,
        file_id: UUID,
        expiration: int = 3600,
    ) -> str:
        """Generate a presigned download URL."""
        if not self.s3_client:
            raise StorageError("S3 not configured", "S3_NOT_CONFIGURED")

        file_record = await self.get_file(organization_id, file_id)
        if not file_record:
            raise FileNotFoundError(file_id)

        if file_record.status != StorageStatus.READY:
            raise StorageError(
                f"File not ready for download: {file_record.status.value}",
                "FILE_NOT_READY",
            )

        try:
            download_url = self.s3_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": file_record.storage_key,
                },
                ExpiresIn=expiration,
            )
            return download_url
        except ClientError as e:
            raise StorageError(f"Failed to generate download URL: {e}", "S3_ERROR")

    async def delete_file(
        self,
        organization_id: UUID,
        file_id: UUID,
        actor_id: UUID,
        permanent: bool = False,
    ) -> StoredFile:
        """Delete or soft-delete a file."""
        stmt = select(StoredFile).where(
            StoredFile.id == file_id,
            StoredFile.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        file_record = result.scalar_one_or_none()

        if not file_record:
            raise FileNotFoundError(file_id)

        if permanent:
            # Hard delete from S3
            if self.s3_client:
                try:
                    self.s3_client.delete_object(
                        Bucket=self._bucket,
                        Key=file_record.storage_key,
                    )
                except ClientError:
                    pass  # Ignore S3 errors during delete
            await self.session.delete(file_record)
        else:
            # Soft delete
            file_record.status = StorageStatus.DELETED
            file_record.deleted_at = datetime.utcnow()
            file_record.updated_at = datetime.utcnow()

        await self.session.commit()
        return file_record

    async def list_files(
        self,
        organization_id: UUID,
        *,
        status: str | None = None,
        file_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[StoredFile], int]:
        """List files with pagination."""
        stmt = select(StoredFile).where(StoredFile.organization_id == organization_id)
        count_stmt = select(func.count()).where(StoredFile.organization_id == organization_id)

        if status:
            stmt = stmt.where(StoredFile.status == status)
            count_stmt = count_stmt.where(StoredFile.status == status)

        if file_type:
            stmt = stmt.where(StoredFile.file_type == file_type)
            count_stmt = count_stmt.where(StoredFile.file_type == file_type)

        stmt = stmt.order_by(StoredFile.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        files = list(result.scalars().all())

        count_result = await self.session.execute(count_stmt)
        total = count_result.scalar_one()

        return files, total