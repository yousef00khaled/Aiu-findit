"""API tests for /api/v1/items/{item_id}/claims endpoint."""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.claim import Claim, ClaimStatus
from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User


def _claim_payload(**overrides) -> dict:
    """Return a valid ClaimCreate JSON payload."""
    data = {
        "claimant_name": "Amina Ali",
        "claimant_contact": "amina@aiu.edu",
        "proof_description": "Black leather wallet inside with student ID.",
    }
    data.update(overrides)
    return data


def _create_item(
    db_session: Session,
    *,
    item_type: ItemType = ItemType.FOUND,
    status: ItemStatus = ItemStatus.OPEN,
) -> Item:
    """Insert an Item directly into the isolated test database."""
    item = Item(
        title="Black Backpack",
        description="Found near the library entrance.",
        item_type=item_type,
        location="Library",
        event_date=date(2026, 12, 17),
        status=status,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def test_submit_claim_success(
    client: TestClient,
    db_session: Session,
    student_user: User,
    student_headers: dict[str, str],
) -> None:
    """POST /api/v1/items/{item_id}/claims creates a PENDING claim and records claimant."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)

    response = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(),
        headers=student_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert body["item_id"] == str(item.id)
    assert body["claimant_name"] == "Amina Ali"
    assert body["claimant_contact"] == "amina@aiu.edu"
    assert body["proof_description"] == "Black leather wallet inside with student ID."
    assert body["status"] == "PENDING"
    assert body["reviewer_note"] is None
    assert body["created_at"] is not None
    assert body["reviewed_at"] is None

    claim_in_db = db_session.get(Claim, uuid.UUID(body["id"]))
    assert claim_in_db is not None
    assert claim_in_db.claimant_user_id == student_user.id


def test_submit_claim_nonexistent_item_returns_404(
    client: TestClient, student_headers: dict[str, str]
) -> None:
    """POST /api/v1/items/{item_id}/claims returns 404 when item does not exist."""
    missing_id = uuid.uuid4()
    response = client.post(
        f"/api/v1/items/{missing_id}/claims",
        json=_claim_payload(),
        headers=student_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


def test_submit_claim_for_lost_item_returns_409(
    client: TestClient, db_session: Session, student_headers: dict[str, str]
) -> None:
    """POST /api/v1/items/{item_id}/claims rejects LOST items with 409."""
    lost_item = _create_item(db_session, item_type=ItemType.LOST, status=ItemStatus.OPEN)

    response = client.post(
        f"/api/v1/items/{lost_item.id}/claims",
        json=_claim_payload(),
        headers=student_headers,
    )

    assert response.status_code == 409


@pytest.mark.parametrize("non_open_status", [ItemStatus.CLAIMED, ItemStatus.RETURNED])
def test_submit_claim_for_non_open_item_returns_409(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    non_open_status: ItemStatus,
) -> None:
    """POST /api/v1/items/{item_id}/claims rejects CLAIMED and RETURNED items with 409."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=non_open_status)

    response = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(),
        headers=student_headers,
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"claimant_name": "   ", "claimant_contact": "a@aiu.edu", "proof_description": "x"},
        {"claimant_name": "Amina", "claimant_contact": "", "proof_description": "x"},
        {"claimant_name": "Amina", "claimant_contact": "a@aiu.edu", "proof_description": "   "},
    ],
)
def test_submit_claim_invalid_body_returns_422(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    bad_payload: dict,
) -> None:
    """POST /api/v1/items/{item_id}/claims rejects invalid/blank payloads with 422."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)

    response = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=bad_payload,
        headers=student_headers,
    )

    assert response.status_code == 422


def test_list_item_claims_orders_newest_first_and_excludes_other_items(
    client: TestClient, db_session: Session, staff_headers: dict[str, str]
) -> None:
    """GET /api/v1/items/{item_id}/claims returns only that item's claims, newest first."""
    item_a = _create_item(db_session)
    item_b = _create_item(db_session)

    now = datetime.now(timezone.utc)
    older_claim = Claim(
        item_id=item_a.id,
        claimant_name="Older Claimant",
        claimant_contact="old@aiu.edu",
        proof_description="Older proof",
        status=ClaimStatus.PENDING,
        created_at=now - timedelta(hours=2),
    )
    newer_claim = Claim(
        item_id=item_a.id,
        claimant_name="Newer Claimant",
        claimant_contact="new@aiu.edu",
        proof_description="Newer proof",
        status=ClaimStatus.REJECTED,
        created_at=now,
    )
    other_item_claim = Claim(
        item_id=item_b.id,
        claimant_name="Other Item Claimant",
        claimant_contact="other@aiu.edu",
        proof_description="Other proof",
        status=ClaimStatus.PENDING,
        created_at=now,
    )
    db_session.add_all([older_claim, newer_claim, other_item_claim])
    db_session.commit()

    response = client.get(f"/api/v1/items/{item_a.id}/claims", headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert [c["claimant_name"] for c in body] == ["Newer Claimant", "Older Claimant"]
    assert all(c["item_id"] == str(item_a.id) for c in body)


@pytest.mark.parametrize(
    "filter_status,expected_name",
    [
        ("PENDING", "Pending Claimant"),
        ("APPROVED", "Approved Claimant"),
        ("REJECTED", "Rejected Claimant"),
    ],
)
def test_list_item_claims_filters_by_status(
    client: TestClient,
    db_session: Session,
    staff_headers: dict[str, str],
    filter_status: str,
    expected_name: str,
) -> None:
    """GET /api/v1/items/{item_id}/claims filters by PENDING, APPROVED, and REJECTED."""
    item = _create_item(db_session)
    db_session.add_all(
        [
            Claim(
                item_id=item.id,
                claimant_name="Pending Claimant",
                claimant_contact="p@aiu.edu",
                proof_description="p",
                status=ClaimStatus.PENDING,
            ),
            Claim(
                item_id=item.id,
                claimant_name="Approved Claimant",
                claimant_contact="a@aiu.edu",
                proof_description="a",
                status=ClaimStatus.APPROVED,
            ),
            Claim(
                item_id=item.id,
                claimant_name="Rejected Claimant",
                claimant_contact="r@aiu.edu",
                proof_description="r",
                status=ClaimStatus.REJECTED,
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        f"/api/v1/items/{item.id}/claims",
        params={"status": filter_status},
        headers=staff_headers,
    )
    assert response.status_code == 200
    assert [c["claimant_name"] for c in response.json()] == [expected_name]


def test_list_item_claims_returns_empty_list_when_none_match(
    client: TestClient, db_session: Session, staff_headers: dict[str, str]
) -> None:
    """GET /api/v1/items/{item_id}/claims returns [] when item exists with no matching claims."""
    item = _create_item(db_session)

    empty_resp = client.get(f"/api/v1/items/{item.id}/claims", headers=staff_headers)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    db_session.add(
        Claim(
            item_id=item.id,
            claimant_name="Only Pending",
            claimant_contact="p@aiu.edu",
            proof_description="p",
            status=ClaimStatus.PENDING,
        )
    )
    db_session.commit()

    filtered_empty = client.get(
        f"/api/v1/items/{item.id}/claims",
        params={"status": "APPROVED"},
        headers=staff_headers,
    )
    assert filtered_empty.status_code == 200
    assert filtered_empty.json() == []


def test_list_item_claims_nonexistent_item_returns_404(
    client: TestClient, staff_headers: dict[str, str]
) -> None:
    """GET /api/v1/items/{item_id}/claims returns 404 for a nonexistent item."""
    missing_id = uuid.uuid4()
    response = client.get(f"/api/v1/items/{missing_id}/claims", headers=staff_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


def test_list_all_claims_empty_and_newest_first_across_items(
    client: TestClient, db_session: Session, staff_headers: dict[str, str]
) -> None:
    """GET /api/v1/claims returns [] when empty, then all claims newest first."""
    empty_resp = client.get("/api/v1/claims", headers=staff_headers)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    item_a = _create_item(db_session)
    item_b = _create_item(db_session)
    now = datetime.now(timezone.utc)

    db_session.add_all(
        [
            Claim(
                item_id=item_a.id,
                claimant_name="First Claim",
                claimant_contact="1@aiu.edu",
                proof_description="p1",
                status=ClaimStatus.PENDING,
                created_at=now - timedelta(hours=2),
            ),
            Claim(
                item_id=item_b.id,
                claimant_name="Second Claim",
                claimant_contact="2@aiu.edu",
                proof_description="p2",
                status=ClaimStatus.APPROVED,
                created_at=now,
            ),
        ]
    )
    db_session.commit()

    response = client.get("/api/v1/claims", headers=staff_headers)
    assert response.status_code == 200
    assert [c["claimant_name"] for c in response.json()] == [
        "Second Claim",
        "First Claim",
    ]


@pytest.mark.parametrize(
    "filter_status,expected_name",
    [
        ("PENDING", "Pending Queue Claim"),
        ("APPROVED", "Approved Queue Claim"),
        ("REJECTED", "Rejected Queue Claim"),
    ],
)
def test_list_all_claims_filters_by_status(
    client: TestClient,
    db_session: Session,
    staff_headers: dict[str, str],
    filter_status: str,
    expected_name: str,
) -> None:
    """GET /api/v1/claims filters across items by PENDING, APPROVED, and REJECTED."""
    item_a = _create_item(db_session)
    item_b = _create_item(db_session)
    db_session.add_all(
        [
            Claim(
                item_id=item_a.id,
                claimant_name="Pending Queue Claim",
                claimant_contact="p@aiu.edu",
                proof_description="p",
                status=ClaimStatus.PENDING,
            ),
            Claim(
                item_id=item_b.id,
                claimant_name="Approved Queue Claim",
                claimant_contact="a@aiu.edu",
                proof_description="a",
                status=ClaimStatus.APPROVED,
            ),
            Claim(
                item_id=item_a.id,
                claimant_name="Rejected Queue Claim",
                claimant_contact="r@aiu.edu",
                proof_description="r",
                status=ClaimStatus.REJECTED,
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        "/api/v1/claims",
        params={"status": filter_status},
        headers=staff_headers,
    )
    assert response.status_code == 200
    assert [c["claimant_name"] for c in response.json()] == [expected_name]


def test_review_claim_approve_transitions_item_and_rejects_other_pending(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """Approving a claim sets item to CLAIMED and auto-rejects competing PENDING claims."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)

    c1 = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(claimant_name="Winner"),
        headers=student_headers,
    ).json()
    c2 = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(claimant_name="Runner Up"),
        headers=student_headers,
    ).json()
    already_rejected = Claim(
        item_id=item.id,
        claimant_name="Earlier Rejected",
        claimant_contact="early@aiu.edu",
        proof_description="old",
        status=ClaimStatus.REJECTED,
        reviewer_note="Original note",
    )
    db_session.add(already_rejected)
    db_session.commit()

    resp = client.patch(
        f"/api/v1/claims/{c1['id']}/review",
        json={"status": "APPROVED", "reviewer_note": "Verified student ID"},
        headers=staff_headers,
    )
    assert resp.status_code == 200
    approved = resp.json()
    assert approved["status"] == "APPROVED"
    assert approved["reviewer_note"] == "Verified student ID"
    assert approved["reviewed_at"] is not None

    # Item moved to CLAIMED
    item_resp = client.get(f"/api/v1/items/{item.id}")
    assert item_resp.json()["status"] == "CLAIMED"

    # Competing PENDING claim was auto-rejected with an explanation note
    c2_db = db_session.get(Claim, uuid.UUID(c2["id"]))
    db_session.refresh(c2_db)
    assert c2_db.status is ClaimStatus.REJECTED
    assert c2_db.reviewed_at is not None
    assert "approved" in (c2_db.reviewer_note or "").lower()

    # Pre-existing REJECTED claim kept its original note
    db_session.refresh(already_rejected)
    assert already_rejected.reviewer_note == "Original note"


def test_review_claim_reject_keeps_item_open_and_leaves_other_pending(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """Rejecting a claim leaves the item OPEN and does not touch other PENDING claims."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)

    c1 = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(claimant_name="First"),
        headers=student_headers,
    ).json()
    c2 = client.post(
        f"/api/v1/items/{item.id}/claims",
        json=_claim_payload(claimant_name="Second"),
        headers=student_headers,
    ).json()

    resp = client.patch(
        f"/api/v1/claims/{c1['id']}/review",
        json={"status": "REJECTED", "reviewer_note": "Serial number did not match"},
        headers=staff_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "REJECTED"
    assert body["reviewer_note"] == "Serial number did not match"
    assert body["reviewed_at"] is not None

    assert client.get(f"/api/v1/items/{item.id}").json()["status"] == "OPEN"
    c2_db = db_session.get(Claim, uuid.UUID(c2["id"]))
    db_session.refresh(c2_db)
    assert c2_db.status is ClaimStatus.PENDING
    assert c2_db.reviewed_at is None


def test_review_claim_missing_claim_returns_404(
    client: TestClient, staff_headers: dict[str, str]
) -> None:
    """PATCH /api/v1/claims/{claim_id}/review returns 404 when claim does not exist."""
    resp = client.patch(
        f"/api/v1/claims/{uuid.uuid4()}/review",
        json={"status": "APPROVED"},
        headers=staff_headers,
    )
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Claim not found"


@pytest.mark.parametrize("initial_status", [ClaimStatus.APPROVED, ClaimStatus.REJECTED])
def test_review_claim_non_pending_returns_409(
    client: TestClient,
    db_session: Session,
    staff_headers: dict[str, str],
    initial_status: ClaimStatus,
) -> None:
    """Reviewing an already APPROVED or REJECTED claim returns 409."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)
    claim = Claim(
        item_id=item.id,
        claimant_name="Test",
        claimant_contact="t@aiu.edu",
        proof_description="proof",
        status=initial_status,
    )
    db_session.add(claim)
    db_session.commit()
    db_session.refresh(claim)

    resp = client.patch(
        f"/api/v1/claims/{claim.id}/review",
        json={"status": "REJECTED"},
        headers=staff_headers,
    )
    assert resp.status_code == 409


def test_review_claim_approve_on_non_open_item_returns_409(
    client: TestClient, db_session: Session, staff_headers: dict[str, str]
) -> None:
    """Approving a PENDING claim whose item is no longer OPEN returns 409."""
    item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.CLAIMED)
    claim = Claim(
        item_id=item.id,
        claimant_name="Late Claim",
        claimant_contact="late@aiu.edu",
        proof_description="proof",
        status=ClaimStatus.PENDING,
    )
    db_session.add(claim)
    db_session.commit()
    db_session.refresh(claim)

    resp = client.patch(
        f"/api/v1/claims/{claim.id}/review",
        json={"status": "APPROVED"},
        headers=staff_headers,
    )
    assert resp.status_code == 409


def test_item_status_rules_require_approved_claim_for_return(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """Direct OPEN->CLAIMED is rejected, and CLAIMED->RETURNED requires an APPROVED claim."""
    open_item = _create_item(db_session, item_type=ItemType.FOUND, status=ItemStatus.OPEN)
    assert (
        client.patch(
            f"/api/v1/items/{open_item.id}/status",
            json={"status": "CLAIMED"},
            headers=staff_headers,
        ).status_code
        == 409
    )

    claimed_without_approved = _create_item(
        db_session, item_type=ItemType.FOUND, status=ItemStatus.CLAIMED
    )
    no_claim_return = client.patch(
        f"/api/v1/items/{claimed_without_approved.id}/status",
        json={"status": "RETURNED"},
        headers=staff_headers,
    )
    assert no_claim_return.status_code == 409

    # Submit & approve a claim, then mark as RETURNED
    claim = client.post(
        f"/api/v1/items/{open_item.id}/claims",
        json=_claim_payload(),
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
    returned = client.patch(
        f"/api/v1/items/{open_item.id}/status",
        json={"status": "RETURNED"},
        headers=staff_headers,
    )
    assert returned.status_code == 200
    assert returned.json()["status"] == "RETURNED"
