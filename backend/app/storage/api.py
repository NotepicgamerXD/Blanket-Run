"""Storage API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentOrganization,
    CurrentUser,
    DatabaseSession,
    IdempotencyKey,
    OrganizationID,
    Pagination,
    require_perm,
)
from app.storage.models import (
    StoredFile,
    StorageStatus,
    FileType,
)
from app.storage.service import (
    StorageService,
    StorageError,
    FileNotFoundError,
)

router = APIRouter(prefix="/storage", tags=["storage"])


# Dependency injection
async def get_storage_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> StorageService:
    """Get storage service."""
    return StorageService(session=session)


# ═══════════════════════════════════════════════════════════════════════════
# File Upload Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/upload-url",
    status_code=status.HTTP_201_CREATED,
    summary="Get presigned upload URL",
    description="Generate a presigned URL for direct S3 upload.",
)
async def create_upload_url(
    filename: str = Query(..., description="Original filename"),
    content_type: str = Query(..., description="MIME content type"),
    file_size: int = Query(..., gt=0, description="File size in bytes"),
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Generate a presigned URL for direct S3 upload."""
    from uuid import UUID

    try:
        result = await service.create_upload_url(
            organization_id=org_id,
            actor_id=UUID(actor_id) if actor_id else None,
            filename=filename,
            content_type=content_type,
            file_size=file_size,
        )
        return {
            "file_id": str(result["file_id"]),
            "upload_url": result["upload_url"],
            "storage_key": result["storage_key"],
            "expires_in": result["expires_in"],
        }
    except StorageError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/{file_id}/confirm",
    status_code=status.HTTP_200_OK,
    summary="Confirm upload",
    description="Confirm file upload and optionally verify checksum.",
)
async def confirm_upload(
    file_id: UUID,
    checksum: str | None = Query(None, description="SHA256 checksum"),
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Confirm file upload and optionally verify checksum."""
    from uuid import UUID

    try:
        file_record = await service.confirm_upload(
            organization_id=org_id,
            file_id=file_id,
            actor_id=UUID(actor_id) if actor_id else None,
            checksum=checksum,
        )
        return {
            "file_id": str(file_record.id),
            "status": file_record.status.value,
            "checksum": file_record.checksum,
            "completed_at": file_record.completed_at.isoformat() if file_record.completed_at else None,
            "message": "Upload confirmed successfully",
        }
    except (FileNotFoundError, StorageError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/{file_id}/download-url",
    summary="Get download URL",
    description="Generate a presigned download URL.",
)
async def generate_download_url(
    file_id: UUID,
    expiration: int = Query(3600, ge=60, le=86400, description="URL expiration in seconds"),
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Generate a presigned download URL."""
    try:
        download_url = await service.generate_download_url(
            organization_id=org_id,
            file_id=file_id,
            expiration=expiration,
        )
        return {
            "file_id": str(file_id),
            "download_url": download_url,
            "expires_in": expiration,
        }
    except (FileNotFoundError, StorageError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ════════════════════════════════════════════════════════════════════════════
# File Management Endpoints
# ═══════════════════════════════════════════════════════════════════════════

@router.get(
    "/{file_id}",
    summary="Get file metadata",
    description="Retrieve file metadata by ID.",
)
async def get_file(
    file_id: UUID,
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get file metadata by ID."""
    file_record = await service.get_file(org_id, file_id)
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    return {
        "id": str(file_record.id),
        "organization_id": str(file_record.organization_id),
        "original_filename": file_record.original_filename,
        "content_type": file_record.content_type,
        "file_size": file_record.file_size,
        "file_type": file_record.file_type.value,
        "storage_key": file_record.storage_key,
        "bucket_name": file_record.bucket_name,
        "region": file_record.region,
        "status": file_record.status.value,
        "checksum": file_record.checksum,
        "width": file_record.width,
        "height": file_record.height,
        "page_count": file_record.page_count,
        "uploaded_by": str(file_record.uploaded_by),
        "created_at": file_record.created_at.isoformat() if file_record.created_at else None,
        "updated_at": file_record.updated_at.isoformat() if file_record.updated_at else None,
        "completed_at": file_record.completed_at.isoformat() if file_record.completed_at else None,
        "deleted_at": file_record.deleted_at.isoformat() if file_record.deleted_at else None,
    }


@router.get(
    "/",
    summary="List files",
    description="List files for the organization with pagination and filters.",
)
async def list_files(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    file_type: str | None = Query(None, description="Filter by file type"),
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List files for the organization."""
    from app.storage.models import StorageStatus, FileType

    status_enum = None
    if status_filter:
        try:
            status_enum = StorageStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    type_enum = None
    if file_type:
        try:
            type_enum = FileType(file_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type: {file_type}",
            )

    files, total = await service.list_files(
        organization_id=org_id,
        status=status_enum,
        file_type=type_enum,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return {
        "items": [
            {
                "id": str(f.id),
                "original_filename": f.original_filename,
                "content_type": f.content_type,
                "file_size": f.file_size,
                "file_type": f.file_type.value,
                "status": f.status.value,
                "created_at": f.created_at.isoformat() if f.created_at else None,
                "updated_at": f.updated_at.isoformat() if f.updated_at else None,
            }
            for f in files
        ],
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.delete(
    "/{file_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete file",
    description="Delete or soft-delete a file.",
)
async def delete_file(
    file_id: UUID,
    permanent: bool = Query(False, description="Permanently delete from S3"),
    service: StorageService = Depends(get_storage_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Delete or soft-delete a file."""
    from uuid import UUID

    try:
        file_record = await service.delete_file(
            organization_id=org_id,
            file_id=file_id,
            actor_id=UUID(actor_id) if actor_id else None,
            permanent=permanent,
        )
        return {
            "file_id": str(file_record.id),
            "status": file_record.status.value,
            "message": "File deleted permanently" if permanent else "File moved to trash",
        }
    except (FileNotFoundError, StorageError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )