"""Tests for POST /api/v1/uploads/images and image ownership enforcement."""

import re
import uuid
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.user import User

JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01"
PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBPVP8 \x18\x00\x00\x00"


@pytest.fixture
def mock_s3(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Configure S3 settings and return a mocked boto3 S3 client."""
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")

    client_mock = MagicMock()
    client_mock.generate_presigned_url.return_value = (
        "https://aiu-findit-test-bucket.s3.amazonaws.com/presigned-test-url"
    )
    monkeypatch.setattr(
        "app.services.s3_service.boto3.client", MagicMock(return_value=client_mock)
    )
    return client_mock


def test_upload_requires_authentication(
    client: TestClient, mock_s3: MagicMock
) -> None:
    """Unauthenticated upload returns 401 and never calls S3."""
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": ("photo.jpg", JPEG_BYTES, "image/jpeg")},
    )
    assert resp.status_code == 401
    mock_s3.put_object.assert_not_called()


@pytest.mark.parametrize(
    "filename,content,mime,expected_ext",
    [
        ("photo.jpg", JPEG_BYTES, "image/jpeg", "jpg"),
        ("pic.png", PNG_BYTES, "image/png", "png"),
        ("img.webp", WEBP_BYTES, "image/webp", "webp"),
    ],
)
def test_upload_valid_images_for_student_and_staff(
    client: TestClient,
    mock_s3: MagicMock,
    student_user: User,
    student_headers: dict[str, str],
    filename: str,
    content: bytes,
    mime: str,
    expected_ext: str,
) -> None:
    """Valid JPEG, PNG, and WebP upload to items/{user_id}/{uuid}.{ext} without public ACL."""
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": (filename, content, mime)},
        headers=student_headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["content_type"] == mime
    assert body["size_bytes"] == len(content)
    assert re.match(
        rf"^items/{student_user.id}/[0-9a-f-]{{36}}\.{expected_ext}$",
        body["image_key"],
    )

    mock_s3.put_object.assert_called_once()
    call_kwargs = mock_s3.put_object.call_args.kwargs
    assert call_kwargs["Bucket"] == "aiu-findit-test-bucket"
    assert call_kwargs["Key"] == body["image_key"]
    assert call_kwargs["Body"] == content
    assert call_kwargs["ContentType"] == mime
    assert "ACL" not in call_kwargs


def test_staff_can_upload_image(
    client: TestClient,
    mock_s3: MagicMock,
    staff_user: User,
    staff_headers: dict[str, str],
) -> None:
    """STAFF users can also upload images scoped to their own user ID."""
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": ("staff.png", PNG_BYTES, "image/png")},
        headers=staff_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["image_key"].startswith(f"items/{staff_user.id}/")


def test_upload_ignores_malicious_filename(
    client: TestClient,
    mock_s3: MagicMock,
    student_user: User,
    student_headers: dict[str, str],
) -> None:
    """Path traversal or weird filenames are ignored in favor of server UUID keys."""
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": ("../../etc/passwd.exe", JPEG_BYTES, "image/jpeg")},
        headers=student_headers,
    )
    assert resp.status_code == 201
    key = resp.json()["image_key"]
    assert ".." not in key and "passwd" not in key and ".exe" not in key
    assert key.startswith(f"items/{student_user.id}/") and key.endswith(".jpg")


def test_upload_rejects_invalid_signature_and_mime_mismatch(
    client: TestClient, mock_s3: MagicMock, student_headers: dict[str, str]
) -> None:
    """Fake JPEG bytes and PNG bytes labeled as JPEG are rejected before S3."""
    fake_jpg = client.post(
        "/api/v1/uploads/images",
        files={"file": ("fake.jpg", b"not-a-real-image-at-all", "image/jpeg")},
        headers=student_headers,
    )
    assert fake_jpg.status_code == 415

    mismatch = client.post(
        "/api/v1/uploads/images",
        files={"file": ("wrong.jpg", PNG_BYTES, "image/jpeg")},
        headers=student_headers,
    )
    assert mismatch.status_code == 415
    mock_s3.put_object.assert_not_called()


def test_upload_rejects_empty_file(
    client: TestClient, mock_s3: MagicMock, student_headers: dict[str, str]
) -> None:
    """Empty 0-byte uploads are rejected with 400 without calling S3."""
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
        headers=student_headers,
    )
    assert resp.status_code == 400
    mock_s3.put_object.assert_not_called()


def test_upload_rejects_oversized_file_over_5mb(
    client: TestClient, mock_s3: MagicMock, student_headers: dict[str, str]
) -> None:
    """Files exceeding 5 MB return 413 without calling S3."""
    oversized = JPEG_BYTES + (b"\x00" * (5 * 1024 * 1024 + 1 - len(JPEG_BYTES)))
    resp = client.post(
        "/api/v1/uploads/images",
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
        headers=student_headers,
    )
    assert resp.status_code == 413
    mock_s3.put_object.assert_not_called()


def test_upload_handles_s3_config_and_operation_failures(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    student_headers: dict[str, str],
) -> None:
    """Missing S3 config returns 503 and S3 ClientError returns sanitized 502."""
    monkeypatch.setattr(settings, "aws_region", None)
    monkeypatch.setattr(settings, "s3_bucket_name", None)
    unconfigured = client.post(
        "/api/v1/uploads/images",
        files={"file": ("photo.jpg", JPEG_BYTES, "image/jpeg")},
        headers=student_headers,
    )
    assert unconfigured.status_code == 503

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(settings, "s3_bucket_name", "aiu-findit-test-bucket")
    failing_client = MagicMock()
    failing_client.put_object.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Secret IAM error"}},
        "PutObject",
    )
    monkeypatch.setattr(
        "app.services.s3_service.boto3.client", MagicMock(return_value=failing_client)
    )
    failed = client.post(
        "/api/v1/uploads/images",
        files={"file": ("photo.jpg", JPEG_BYTES, "image/jpeg")},
        headers=student_headers,
    )
    assert failed.status_code == 502
    assert "Secret IAM error" not in failed.text


def test_image_ownership_enforced_when_creating_and_updating_items(
    client: TestClient,
    mock_s3: MagicMock,
    student_user: User,
    staff_user: User,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """Users cannot attach another user's uploaded image_key or arbitrary keys to an item."""
    # Staff uploads an image
    staff_upload = client.post(
        "/api/v1/uploads/images",
        files={"file": ("staff.jpg", JPEG_BYTES, "image/jpeg")},
        headers=staff_headers,
    )
    assert staff_upload.status_code == 201
    staff_image_key = staff_upload.json()["image_key"]

    # Student tries to attach staff's image_key -> 403
    stolen = client.post(
        "/api/v1/items",
        json={
            "title": "Stolen Image Item",
            "description": "Trying to use another user's S3 key",
            "item_type": "FOUND",
            "location": "Library",
            "event_date": "2026-12-17",
            "image_key": staff_image_key,
        },
        headers=student_headers,
    )
    assert stolen.status_code == 403

    # Student tries an arbitrary/malformed image_key -> 400
    arbitrary = client.post(
        "/api/v1/items",
        json={
            "title": "Arbitrary Key Item",
            "description": "Trying to pass raw key",
            "item_type": "FOUND",
            "location": "Library",
            "event_date": "2026-12-17",
            "image_key": "items/arbitrary-key.jpg",
        },
        headers=student_headers,
    )
    assert arbitrary.status_code == 400

    # Student uploads their own image and attaches it -> 201
    student_upload = client.post(
        "/api/v1/uploads/images",
        files={"file": ("mine.png", PNG_BYTES, "image/png")},
        headers=student_headers,
    )
    assert student_upload.status_code == 201
    student_image_key = student_upload.json()["image_key"]

    created = client.post(
        "/api/v1/items",
        json={
            "title": "My Backpack",
            "description": "With my own uploaded image",
            "item_type": "FOUND",
            "location": "Library",
            "event_date": "2026-12-17",
            "image_key": student_image_key,
        },
        headers=student_headers,
    )
    assert created.status_code == 201
    assert created.json()["image_key"] == student_image_key

    # Staff can still clear image_key to null on PATCH, or reject unrelated third-party keys
    unrelated_key = f"items/{uuid.uuid4()}/{uuid.uuid4()}.jpg"
    bad_patch = client.patch(
        f"/api/v1/items/{created.json()['id']}",
        json={"image_key": unrelated_key},
        headers=staff_headers,
    )
    assert bad_patch.status_code == 403

    cleared = client.patch(
        f"/api/v1/items/{created.json()['id']}",
        json={"image_key": None},
        headers=staff_headers,
    )
    assert cleared.status_code == 200
    assert cleared.json()["image_key"] is None
