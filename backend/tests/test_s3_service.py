"""Unit tests for Amazon S3 service (no real AWS calls)."""

from unittest.mock import MagicMock

import pytest
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.services.s3_service import (
    S3ConfigurationError,
    S3OperationError,
    generate_presigned_get_url,
)


def test_presigned_url_requires_s3_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing AWS_REGION or S3_BUCKET_NAME raises S3ConfigurationError."""
    monkeypatch.setattr(settings, "aws_region", None)
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    with pytest.raises(S3ConfigurationError):
        generate_presigned_get_url("items/sample.jpg")

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    with pytest.raises(S3ConfigurationError):
        generate_presigned_get_url("items/sample.jpg")


def test_presigned_url_rejects_empty_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Blank object keys raise ValueError before calling boto3."""
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    with pytest.raises(ValueError):
        generate_presigned_get_url("   ")


def test_presigned_url_success_uses_configured_bucket_key_and_expiration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """generate_presigned_get_url passes expected Bucket, Key, and ExpiresIn to boto3."""
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")
    monkeypatch.setattr(settings, "s3_presigned_url_expire_seconds", 300)

    mock_client = MagicMock()
    mock_client.generate_presigned_url.return_value = (
        "https://aiu-findit-test-bucket.s3.amazonaws.com/items/abc.jpg?sig=123"
    )
    mock_boto_client = MagicMock(return_value=mock_client)
    monkeypatch.setattr("app.services.s3_service.boto3.client", mock_boto_client)

    url = generate_presigned_get_url("items/abc.jpg")

    assert url == "https://aiu-findit-test-bucket.s3.amazonaws.com/items/abc.jpg?sig=123"
    mock_boto_client.assert_called_once_with("s3", region_name="us-east-1")
    mock_client.generate_presigned_url.assert_called_once_with(
        "get_object",
        Params={"Bucket": "aiu-findit-test-bucket", "Key": "items/abc.jpg"},
        ExpiresIn=300,
    )


def test_presigned_url_handles_boto_client_error_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ClientError / BotoCoreError are wrapped in S3OperationError without leaking details."""
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")

    mock_client = MagicMock()
    mock_client.generate_presigned_url.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Sensitive IAM details"}},
        "GetObject",
    )
    monkeypatch.setattr(
        "app.services.s3_service.boto3.client", MagicMock(return_value=mock_client)
    )

    with pytest.raises(S3OperationError) as exc_info:
        generate_presigned_get_url("items/abc.jpg")
    assert "Sensitive IAM details" not in str(exc_info.value)

    mock_client.generate_presigned_url.side_effect = BotoCoreError()
    with pytest.raises(S3OperationError):
        generate_presigned_get_url("items/abc.jpg")


def test_presigned_url_default_and_custom_expiration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default expiration is 300s and a valid custom expires_in is forwarded to boto3."""
    assert Settings(_env_file=None).s3_presigned_url_expire_seconds == 300

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")

    mock_client = MagicMock()
    mock_client.generate_presigned_url.return_value = "https://example.com/signed"
    monkeypatch.setattr(
        "app.services.s3_service.boto3.client", MagicMock(return_value=mock_client)
    )

    url = generate_presigned_get_url("items/abc.jpg", expires_in=600)
    assert url == "https://example.com/signed"
    mock_client.generate_presigned_url.assert_called_once_with(
        "get_object",
        Params={"Bucket": "aiu-findit-test-bucket", "Key": "items/abc.jpg"},
        ExpiresIn=600,
    )


@pytest.mark.parametrize("bad_expiration", [0, -1, -300, 3601, 7200])
def test_presigned_url_rejects_invalid_expiration_values(
    monkeypatch: pytest.MonkeyPatch, bad_expiration: int
) -> None:
    """Zero, negative, and >3600 expirations raise ValueError (arg or config)."""
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")

    with pytest.raises(ValueError):
        generate_presigned_get_url("items/abc.jpg", expires_in=bad_expiration)

    monkeypatch.setattr(settings, "s3_presigned_url_expire_seconds", bad_expiration)
    with pytest.raises(ValueError):
        generate_presigned_get_url("items/abc.jpg")


@pytest.mark.parametrize("bad_expiration", [0, -10, 3601])
def test_settings_rejects_invalid_s3_expiration(bad_expiration: int) -> None:
    """Settings rejects s3_presigned_url_expire_seconds outside 1..3600."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, s3_presigned_url_expire_seconds=bad_expiration)
