"""API tests for /api/v1/items endpoints."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User
from app.services.s3_service import S3ConfigurationError, S3OperationError


def _sample_payload(**overrides) -> dict:
    """Return a valid ItemCreate JSON payload."""
    data = {
        "title": "Black Backpack",
        "description": "Found near the main library entrance.",
        "item_type": "FOUND",
        "location": "Library, 1st floor",
        "event_date": "2026-12-17",
        "image_key": None,
    }
    data.update(overrides)
    return data


def test_create_item_success(
    client: TestClient,
    db_session: Session,
    student_user: User,
    student_headers: dict[str, str],
) -> None:
    """POST /api/v1/items creates an item with server defaults and records owner."""
    owned_key = f"items/{student_user.id}/{uuid.uuid4()}.jpg"
    payload = _sample_payload(image_key=owned_key)
    response = client.post("/api/v1/items", json=payload, headers=student_headers)

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])  # valid UUID
    assert body["title"] == payload["title"]
    assert body["description"] == payload["description"]
    assert body["item_type"] == "FOUND"
    assert body["location"] == payload["location"]
    assert body["event_date"] == "2026-12-17"
    assert body["image_key"] == owned_key
    assert body["status"] == "OPEN"
    assert body["created_at"] is not None

    item_in_db = db_session.get(Item, uuid.UUID(body["id"]))
    assert item_in_db is not None
    assert item_in_db.created_by_user_id == student_user.id


def test_list_items(client: TestClient, db_session: Session) -> None:
    """GET /api/v1/items returns [] when empty and orders items newest first."""
    empty_response = client.get("/api/v1/items")
    assert empty_response.status_code == 200
    assert empty_response.json() == []

    now = datetime.now(timezone.utc)
    older = Item(
        title="Older Item",
        description="First item",
        item_type=ItemType.LOST,
        location="Cafeteria",
        event_date=datetime(2026, 12, 16).date(),
        created_at=now - timedelta(hours=2),
    )
    newer = Item(
        title="Newer Item",
        description="Second item",
        item_type=ItemType.FOUND,
        location="Hall B",
        event_date=datetime(2026, 12, 17).date(),
        created_at=now,
    )
    db_session.add_all([older, newer])
    db_session.commit()

    response = client.get("/api/v1/items")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 2
    assert [item["title"] for item in items] == ["Newer Item", "Older Item"]


def test_list_items_filter_by_item_type_and_status(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/v1/items filters by item_type and status."""
    db_session.add_all(
        [
            Item(
                title="Lost Open",
                description="desc",
                item_type=ItemType.LOST,
                location="Loc 1",
                event_date=datetime(2026, 12, 15).date(),
                status=ItemStatus.OPEN,
            ),
            Item(
                title="Found Open",
                description="desc",
                item_type=ItemType.FOUND,
                location="Loc 2",
                event_date=datetime(2026, 12, 16).date(),
                status=ItemStatus.OPEN,
            ),
            Item(
                title="Found Claimed",
                description="desc",
                item_type=ItemType.FOUND,
                location="Loc 3",
                event_date=datetime(2026, 12, 17).date(),
                status=ItemStatus.CLAIMED,
            ),
        ]
    )
    db_session.commit()

    by_type = client.get("/api/v1/items", params={"item_type": "LOST"})
    assert by_type.status_code == 200
    assert [i["title"] for i in by_type.json()] == ["Lost Open"]

    by_status = client.get("/api/v1/items", params={"status": "CLAIMED"})
    assert by_status.status_code == 200
    assert [i["title"] for i in by_status.json()] == ["Found Claimed"]

    by_both = client.get(
        "/api/v1/items",
        params={"item_type": "FOUND", "status": "OPEN"},
    )
    assert by_both.status_code == 200
    assert [i["title"] for i in by_both.json()] == ["Found Open"]


def test_get_item_by_id_success(
    client: TestClient, student_headers: dict[str, str]
) -> None:
    """GET /api/v1/items/{item_id} retrieves an existing item."""
    created = client.post(
        "/api/v1/items", json=_sample_payload(), headers=student_headers
    ).json()
    item_id = created["id"]

    response = client.get(f"/api/v1/items/{item_id}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_item_not_found(client: TestClient) -> None:
    """GET /api/v1/items/{item_id} returns 404 for a nonexistent UUID."""
    missing_id = uuid.uuid4()
    response = client.get(f"/api/v1/items/{missing_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


def test_patch_item_partial_update(
    client: TestClient,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """PATCH /api/v1/items/{item_id} updates only provided fields and allows clearing image_key."""
    created = client.post(
        "/api/v1/items", json=_sample_payload(), headers=student_headers
    ).json()
    item_id = created["id"]

    response = client.patch(
        f"/api/v1/items/{item_id}",
        json={"title": "Updated Backpack", "image_key": None},
        headers=staff_headers,
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "Updated Backpack"
    assert updated["image_key"] is None
    # Unchanged fields remain intact
    assert updated["description"] == created["description"]
    assert updated["location"] == created["location"]
    assert updated["event_date"] == created["event_date"]
    assert updated["item_type"] == created["item_type"]
    assert updated["status"] == created["status"]


@pytest.mark.parametrize("field_name", ["title", "description", "location", "event_date"])
def test_patch_item_rejects_null_for_required_fields(
    client: TestClient,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
    field_name: str,
) -> None:
    """PATCH /api/v1/items/{item_id} rejects explicit null on required fields."""
    created = client.post(
        "/api/v1/items", json=_sample_payload(), headers=student_headers
    ).json()
    item_id = created["id"]

    response = client.patch(
        f"/api/v1/items/{item_id}",
        json={field_name: None},
        headers=staff_headers,
    )
    assert response.status_code == 422


def test_patch_item_status_valid_transitions(
    client: TestClient,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """PATCH /api/v1/items/{item_id}/status allows CLAIMED -> RETURNED after claim approval."""
    created = client.post(
        "/api/v1/items", json=_sample_payload(), headers=student_headers
    ).json()
    item_id = created["id"]
    assert created["status"] == "OPEN"

    # Direct OPEN -> CLAIMED is rejected; claim approval moves the item to CLAIMED
    claim = client.post(
        f"/api/v1/items/{item_id}/claims",
        json={
            "claimant_name": "Amina Ali",
            "claimant_contact": "amina@aiu.edu",
            "proof_description": "Student ID inside",
        },
        headers=student_headers,
    ).json()
    approved = client.patch(
        f"/api/v1/claims/{claim['id']}/review",
        json={"status": "APPROVED"},
        headers=staff_headers,
    )
    assert approved.status_code == 200

    to_returned = client.patch(
        f"/api/v1/items/{item_id}/status",
        json={"status": "RETURNED"},
        headers=staff_headers,
    )
    assert to_returned.status_code == 200
    assert to_returned.json()["status"] == "RETURNED"


def test_patch_item_status_rejects_invalid_transitions(
    client: TestClient,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """PATCH /api/v1/items/{item_id}/status returns 409 for invalid transitions."""
    created = client.post(
        "/api/v1/items", json=_sample_payload(), headers=student_headers
    ).json()
    item_id = created["id"]

    # OPEN -> CLAIMED, OPEN -> RETURNED, and OPEN -> OPEN are all invalid directly
    for target in ("CLAIMED", "RETURNED", "OPEN"):
        resp = client.patch(
            f"/api/v1/items/{item_id}/status",
            json={"status": target},
            headers=staff_headers,
        )
        assert resp.status_code == 409

    # Approve a claim so the item moves to CLAIMED
    claim = client.post(
        f"/api/v1/items/{item_id}/claims",
        json={
            "claimant_name": "Amina Ali",
            "claimant_contact": "amina@aiu.edu",
            "proof_description": "Student ID inside",
        },
        headers=student_headers,
    ).json()
    assert (
        client.patch(
            f"/api/v1/claims/{claim['id']}/review",
            json={"status": "APPROVED"},
            headers=staff_headers,
        ).status_code
        == 200
    )

    for target in ("CLAIMED", "OPEN"):
        resp = client.patch(
            f"/api/v1/items/{item_id}/status",
            json={"status": target},
            headers=staff_headers,
        )
        assert resp.status_code == 409

    # Move to RETURNED, then verify all transitions from RETURNED are invalid
    assert (
        client.patch(
            f"/api/v1/items/{item_id}/status",
            json={"status": "RETURNED"},
            headers=staff_headers,
        ).status_code
        == 200
    )
    for target in ("OPEN", "CLAIMED", "RETURNED"):
        resp = client.patch(
            f"/api/v1/items/{item_id}/status",
            json={"status": target},
            headers=staff_headers,
        )
        assert resp.status_code == 409


def test_item_responses_include_presigned_image_url_only_when_image_key_present(
    client: TestClient,
    db_session: Session,
    student_user: User,
    student_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Items with image_key get presigned image_url; items without image_key skip S3 calls."""
    owned_key = f"items/{student_user.id}/{uuid.uuid4()}.jpg"
    expected_url = f"https://example-bucket.s3.amazonaws.com/{owned_key}?X-Amz-Expires=300"

    mock_presign = MagicMock(return_value=expected_url)
    monkeypatch.setattr("app.api.items.generate_presigned_get_url", mock_presign)

    # Create item with an image
    created_with_img = client.post(
        "/api/v1/items",
        json=_sample_payload(title="With Photo", image_key=owned_key),
        headers=student_headers,
    )
    assert created_with_img.status_code == 201
    with_img_body = created_with_img.json()
    assert with_img_body["image_key"] == owned_key
    assert with_img_body["image_url"] == expected_url
    assert mock_presign.call_count == 1
    mock_presign.assert_called_with(owned_key)

    # Create item without an image -> must not call generate_presigned_get_url
    created_no_img = client.post(
        "/api/v1/items",
        json=_sample_payload(title="Without Photo", image_key=None),
        headers=student_headers,
    )
    assert created_no_img.status_code == 201
    no_img_body = created_no_img.json()
    assert no_img_body["image_key"] is None
    assert no_img_body["image_url"] is None
    assert mock_presign.call_count == 1

    # GET /api/v1/items/{item_id}
    detail_with_img = client.get(f"/api/v1/items/{with_img_body['id']}")
    assert detail_with_img.status_code == 200
    assert detail_with_img.json()["image_url"] == expected_url
    assert detail_with_img.json()["image_key"] == owned_key

    detail_no_img = client.get(f"/api/v1/items/{no_img_body['id']}")
    assert detail_no_img.status_code == 200
    assert detail_no_img.json()["image_url"] is None
    assert mock_presign.call_count == 2

    # GET /api/v1/items (list) -> only calls presign once for the single item with an image
    list_resp = client.get("/api/v1/items")
    assert list_resp.status_code == 200
    by_title = {item["title"]: item for item in list_resp.json()}
    assert by_title["With Photo"]["image_url"] == expected_url
    assert by_title["Without Photo"]["image_url"] is None
    assert mock_presign.call_count == 3


@pytest.mark.parametrize(
    "error_to_raise",
    [
        S3OperationError("Could not generate image URL."),
        S3ConfigurationError("Amazon S3 is not configured."),
    ],
)
def test_items_endpoints_handle_s3_presign_failure_gracefully(
    client: TestClient,
    db_session: Session,
    student_user: User,
    monkeypatch: pytest.MonkeyPatch,
    error_to_raise: Exception,
) -> None:
    """S3 presigning errors degrade image_url to None without breaking item endpoints."""
    key_a = f"items/{student_user.id}/{uuid.uuid4()}.jpg"
    key_b = f"items/{student_user.id}/{uuid.uuid4()}.png"

    item_fail = Item(
        title="Item With S3 Error",
        description="desc",
        item_type=ItemType.FOUND,
        location="Library",
        event_date=datetime(2026, 12, 17).date(),
        image_key=key_a,
    )
    item_ok = Item(
        title="Item With Valid URL",
        description="desc",
        item_type=ItemType.FOUND,
        location="Hall A",
        event_date=datetime(2026, 12, 17).date(),
        image_key=key_b,
    )
    db_session.add_all([item_fail, item_ok])
    db_session.commit()

    def _flaky_presign(object_key: str) -> str:
        if object_key == key_a:
            raise error_to_raise
        return f"https://example-bucket.s3.amazonaws.com/{object_key}?sig=ok"

    monkeypatch.setattr("app.api.items.generate_presigned_get_url", _flaky_presign)

    list_resp = client.get("/api/v1/items")
    assert list_resp.status_code == 200
    by_title = {item["title"]: item for item in list_resp.json()}
    assert by_title["Item With S3 Error"]["image_key"] == key_a
    assert by_title["Item With S3 Error"]["image_url"] is None
    assert by_title["Item With Valid URL"]["image_url"] == (
        f"https://example-bucket.s3.amazonaws.com/{key_b}?sig=ok"
    )

    detail_resp = client.get(f"/api/v1/items/{item_fail.id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["image_key"] == key_a
    assert detail_resp.json()["image_url"] is None
