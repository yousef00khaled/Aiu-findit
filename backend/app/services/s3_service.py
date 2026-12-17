"""Amazon S3 service helpers.

Uses boto3's default AWS credential chain (such as the EC2 IAM instance
profile in AWS) without embedding any AWS access keys or secret keys.
"""

import logging

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


class S3ConfigurationError(Exception):
    """Raised when required Amazon S3 settings are not configured."""


class S3OperationError(Exception):
    """Raised when an Amazon S3 operation fails."""


def _validate_s3_config() -> tuple[str, str]:
    """Return (aws_region, s3_bucket_name) or raise S3ConfigurationError."""
    region = (settings.aws_region or "").strip()
    bucket = (settings.s3_bucket_name or "").strip()
    if not region or not bucket:
        raise S3ConfigurationError(
            "Amazon S3 is not configured (AWS_REGION and S3_BUCKET_NAME are required)."
        )
    return region, bucket


def _get_s3_client(region_name: str):
    """Create a boto3 S3 client using the default AWS credential chain."""
    return boto3.client("s3", region_name=region_name)


def generate_presigned_get_url(
    object_key: str,
    expires_in: int | None = None,
) -> str:
    """Generate a short-lived presigned GET URL for an existing S3 object key."""
    cleaned_key = object_key.strip() if isinstance(object_key, str) else ""
    if not cleaned_key:
        raise ValueError("object_key must be a non-empty string.")

    region, bucket = _validate_s3_config()
    expiration = (
        expires_in
        if expires_in is not None
        else settings.s3_presigned_url_expire_seconds
    )
    if (
        isinstance(expiration, bool)
        or not isinstance(expiration, int)
        or expiration < 1
        or expiration > 3600
    ):
        raise ValueError(
            "Presigned URL expiration must be between 1 and 3600 seconds."
        )

    try:
        client = _get_s3_client(region)
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": cleaned_key},
            ExpiresIn=expiration,
        )
    except (BotoCoreError, ClientError) as error:
        error_code = (
            error.response.get("Error", {}).get("Code", "ClientError")
            if isinstance(error, ClientError)
            else type(error).__name__
        )
        logger.error(
            "Failed to generate presigned GET URL for key '%s' (%s).",
            cleaned_key,
            error_code,
        )
        raise S3OperationError("Could not generate image URL.") from error


def upload_image_bytes(
    object_key: str,
    data: bytes,
    content_type: str,
) -> None:
    """Upload validated image bytes to the private S3 bucket (never sets public ACL)."""
    cleaned_key = object_key.strip() if isinstance(object_key, str) else ""
    if not cleaned_key:
        raise ValueError("object_key must be a non-empty string.")
    if not data:
        raise ValueError("Image data must not be empty.")

    region, bucket = _validate_s3_config()

    try:
        client = _get_s3_client(region)
        client.put_object(
            Bucket=bucket,
            Key=cleaned_key,
            Body=data,
            ContentType=content_type,
        )
    except (BotoCoreError, ClientError) as error:
        error_code = (
            error.response.get("Error", {}).get("Code", "ClientError")
            if isinstance(error, ClientError)
            else type(error).__name__
        )
        logger.error(
            "Failed to upload image to S3 key '%s' (%s).",
            cleaned_key,
            error_code,
        )
        raise S3OperationError("Could not upload image.") from error
