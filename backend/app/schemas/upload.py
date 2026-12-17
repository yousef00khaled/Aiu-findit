"""Pydantic schemas for image upload responses."""

from pydantic import BaseModel


class ImageUploadResponse(BaseModel):
    """Response returned after securely uploading an item image to Amazon S3."""

    image_key: str
    content_type: str
    size_bytes: int
