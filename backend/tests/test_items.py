"""API tests for /api/v1/items endpoints."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User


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
