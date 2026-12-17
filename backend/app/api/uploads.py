"""API routes for secure image uploads to Amazon S3.

Note on orphan S3 objects:
    Uploading an image is a separate step before creating an item report.
    If an upload succeeds (`POST /api/v1/uploads/images`) and the user later
    abandons the form or item creation fails, the S3 object under
    `items/{user_id}/{uuid}.{ext}` may remain unreferenced in S3.
    Because keys are prefixed by `items/{user_id}/` and stored on `Item.image_key`,
    a future background/lifecycle cleanup job can safely identify and remove
    unreferenced keys without changing this API contract.
"""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi import status as http_status

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.upload import ImageUploadResponse
from app.services.s3_service import (
    S3ConfigurationError,
    S3OperationError,
    upload_image_bytes,
)

router = APIRouter(prefix="/uploads", tags=["Uploads"])

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB strict limit
CHUNK_SIZE_BYTES = 64 * 1024  # 64 KB bounded chunk reads


def _detect_image_format(header: bytes) -> tuple[str, str] | None:
    """Detect (mime_type, extension) strictly from file magic bytes."""
    if header.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", ".jpg")
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", ".png")
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return ("image/webp", ".webp")
    return None


@router.post(
    "/images",
    response_model=ImageUploadResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Upload an item image to Amazon S3",
    description=(
        "Upload a JPEG, PNG, or WebP image (max 5 MB) for an authenticated user. "
        "Validates actual file signatures, stores the object privately under "
        "`items/{user_id}/{uuid}.{ext}`, and returns the server-generated `image_key`."
    ),
    responses={
        http_status.HTTP_201_CREATED: {"description": "Image uploaded successfully"},
        http_status.HTTP_400_BAD_REQUEST: {"description": "Empty or invalid file"},
        http_status.HTTP_401_UNAUTHORIZED: {"description": "Missing or invalid token"},
        http_status.HTTP_403_FORBIDDEN: {"description": "User account is inactive"},
        http_status.HTTP_413_CONTENT_TOO_LARGE: {"description": "Image exceeds 5 MB"},
        http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: {
            "description": "Unsupported image type or MIME mismatch"
        },
        http_status.HTTP_502_BAD_GATEWAY: {"description": "S3 upload failed"},
        http_status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Image storage is not configured"
        },
    },
)
async def upload_item_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
) -> ImageUploadResponse:
    """Validate and upload an image to Amazon S3 using bounded chunk reads."""
    chunks: list[bytes] = []
    total_bytes = 0

    try:
        while True:
            chunk = await file.read(CHUNK_SIZE_BYTES)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > MAX_IMAGE_SIZE_BYTES:
                raise HTTPException(
                    status_code=http_status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="Image exceeds the maximum allowed size of 5 MB.",
                )
            chunks.append(chunk)
    finally:
        await file.close()

    if total_bytes == 0:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    data = b"".join(chunks)
    detected = _detect_image_format(data[:16])
    if detected is None:
        raise HTTPException(
            status_code=http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Only JPEG, PNG, and WebP are allowed.",
        )

    detected_mime, extension = detected
    declared_mime = (file.content_type or "").strip().lower()
    if declared_mime and declared_mime != detected_mime:
        raise HTTPException(
            status_code=http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content does not match declared Content-Type.",
        )

    # Server-controlled UUID key scoped to the authenticated uploader.
    object_key = f"items/{current_user.id}/{uuid.uuid4()}{extension}"

    try:
        upload_image_bytes(
            object_key=object_key,
            data=data,
            content_type=detected_mime,
        )
    except S3ConfigurationError as error:
        raise HTTPException(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is not configured.",
        ) from error
    except S3OperationError as error:
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="Could not upload image.",
        ) from error

    return ImageUploadResponse(
        image_key=object_key,
        content_type=detected_mime,
        size_bytes=total_bytes,
    )
