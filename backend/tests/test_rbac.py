"""Tests for authentication dependencies (GET /auth/me) and RBAC enforcement."""

import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.claim import Claim, ClaimStatus
from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User, UserRole


def test_auth_me_returns_authenticated_user(
    client: TestClient, student_user: User, student_headers: dict[str, str]
) -> None:
    """GET /api/v1/auth/me returns safe UserResponse for a valid Bearer token."""
    resp = client.get("/api/v1/auth/me", headers=student_headers)

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == str(student_user.id)
    assert body["email"] == student_user.email
    assert body["full_name"] == student_user.full_name
    assert body["role"] == "STUDENT"
    assert body["is_active"] is True
    assert "password_hash" not in body
    assert "password" not in body


def test_auth_me_rejects_missing_invalid_and_expired_tokens(
    client: TestClient, student_user: User
) -> None:
    """Missing, invalid, and expired tokens all return HTTP 401."""
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer not.a.valid.jwt"},
        ).status_code
        == 401
    )

    expired = create_access_token(
        subject=student_user.id,
        role=student_user.role.value,
        expires_delta=timedelta(seconds=-5),
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired}"},
        ).status_code
        == 401
    )


def test_inactive_user_token_returns_403(
    client: TestClient, db_session: Session
) -> None:
    """A valid JWT belonging to an inactive user is rejected with HTTP 403."""
    inactive = User(
        full_name="Deactivated Staff",
        email="deactivated@aiu.edu",
        password_hash=hash_password("StaffPass123!"),
        role=UserRole.STAFF,
        is_active=False,
    )
    db_session.add(inactive)
    db_session.commit()
    db_session.refresh(inactive)

    token = create_access_token(subject=inactive.id, role=inactive.role.value)
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    assert client.get("/api/v1/claims", headers=headers).status_code == 403


def test_staff_only_endpoints_require_auth_and_staff_role(
    client: TestClient,
    db_session: Session,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """Staff-only endpoints return 401 without token, 403 for STUDENT, and allow STAFF."""
    item = Item(
        title="Silver Watch",
        description="Found near Gym",
        item_type=ItemType.FOUND,
        location="Gym",
        event_date=__import__("datetime").date(2026, 12, 17),
        status=ItemStatus.OPEN,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    claim = Claim(
        item_id=item.id,
        claimant_name="Amina Ali",
        claimant_contact="amina@aiu.edu",
        proof_description="Engraved initials",
        status=ClaimStatus.PENDING,
    )
    db_session.add(claim)
    db_session.commit()
    db_session.refresh(claim)

    staff_requests = [
        ("GET", "/api/v1/claims", None),
        ("GET", f"/api/v1/items/{item.id}/claims", None),
        ("PATCH", f"/api/v1/items/{item.id}", {"title": "Updated Silver Watch"}),
        ("PATCH", f"/api/v1/claims/{claim.id}/review", {"status": "APPROVED"}),
        ("PATCH", f"/api/v1/items/{item.id}/status", {"status": "RETURNED"}),
    ]

    # 1. Missing token -> 401 on every staff-only endpoint
    for method, url, payload in staff_requests:
        resp = client.request(method, url, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated {method} {url}"

    # 2. Invalid token -> 401
    assert (
        client.get(
            "/api/v1/claims", headers={"Authorization": "Bearer bad-token"}
        ).status_code
        == 401
    )

    # 3. STUDENT role -> 403 on every staff-only endpoint
    for method, url, payload in staff_requests:
        resp = client.request(method, url, json=payload, headers=student_headers)
        assert resp.status_code == 403, f"Expected 403 for STUDENT on {method} {url}"

    # 4. STAFF role -> allowed (200)
    for method, url, payload in staff_requests:
        resp = client.request(method, url, json=payload, headers=staff_headers)
        assert resp.status_code == 200, f"Expected 200 for STAFF on {method} {url}"


def test_unauthenticated_item_claim_and_my_claims_return_401(
    client: TestClient, db_session: Session
) -> None:
    """POST /items, POST /items/{id}/claims, and GET /claims/my require auth (401)."""
    item = Item(
        title="Public Watch",
        description="Found near Gate",
        item_type=ItemType.FOUND,
        location="Gate",
        event_date=date(2026, 12, 17),
        status=ItemStatus.OPEN,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    assert (
        client.post(
            "/api/v1/items",
            json={
                "title": "Keys",
                "description": "Silver keys",
                "item_type": "LOST",
                "location": "Cafeteria",
                "event_date": "2026-12-17",
            },
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"/api/v1/items/{item.id}/claims",
            json={
                "claimant_name": "Amina",
                "claimant_contact": "amina@aiu.edu",
                "proof_description": "Blue strap",
            },
        ).status_code
        == 401
    )
    assert client.get("/api/v1/claims/my").status_code == 401

    # Public GET endpoints remain accessible without authentication
    assert client.get("/api/v1/items").status_code == 200
    assert client.get(f"/api/v1/items/{item.id}").status_code == 200


def test_forged_ownership_fields_in_body_are_ignored(
    client: TestClient,
    db_session: Session,
    student_user: User,
    staff_user: User,
    student_headers: dict[str, str],
) -> None:
    """Client-supplied created_by_user_id / claimant_user_id cannot override auth user."""
    item_resp = client.post(
        "/api/v1/items",
        json={
            "title": "Forged Owner Backpack",
            "description": "Black bag",
            "item_type": "FOUND",
            "location": "Library",
            "event_date": "2026-12-17",
            "created_by_user_id": str(staff_user.id),
        },
        headers=student_headers,
    )
    assert item_resp.status_code == 201
    item_id = uuid.UUID(item_resp.json()["id"])
    item_in_db = db_session.get(Item, item_id)
    assert item_in_db.created_by_user_id == student_user.id

    claim_resp = client.post(
        f"/api/v1/items/{item_id}/claims",
        json={
            "claimant_name": "Student",
            "claimant_contact": "student@aiu.edu",
            "proof_description": "Red tag",
            "claimant_user_id": str(staff_user.id),
        },
        headers=student_headers,
    )
    assert claim_resp.status_code == 201
    claim_id = uuid.UUID(claim_resp.json()["id"])
    claim_in_db = db_session.get(Claim, claim_id)
    assert claim_in_db.claimant_user_id == student_user.id


def test_get_my_claims_isolation_filtering_ordering_and_null_exclusion(
    client: TestClient,
    db_session: Session,
    student_user: User,
    staff_user: User,
    student_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    """GET /api/v1/claims/my returns only caller's claims, newest first, excluding NULLs."""
    item = Item(
        title="Campus ID",
        description="Found in Hall A",
        item_type=ItemType.FOUND,
        location="Hall A",
        event_date=date(2026, 12, 17),
        status=ItemStatus.OPEN,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            Claim(
                item_id=item.id,
                claimant_user_id=student_user.id,
                claimant_name="Student Older",
                claimant_contact="student@aiu.edu",
                proof_description="older",
                status=ClaimStatus.REJECTED,
                created_at=now - timedelta(hours=2),
            ),
            Claim(
                item_id=item.id,
                claimant_user_id=student_user.id,
                claimant_name="Student Newer",
                claimant_contact="student@aiu.edu",
                proof_description="newer",
                status=ClaimStatus.PENDING,
                created_at=now,
            ),
            Claim(
                item_id=item.id,
                claimant_user_id=staff_user.id,
                claimant_name="Other User Claim",
                claimant_contact="staff@aiu.edu",
                proof_description="other",
                status=ClaimStatus.PENDING,
                created_at=now,
            ),
            Claim(
                item_id=item.id,
                claimant_user_id=None,
                claimant_name="Legacy Null Claim",
                claimant_contact="legacy@aiu.edu",
                proof_description="legacy",
                status=ClaimStatus.PENDING,
                created_at=now,
            ),
        ]
    )
    db_session.commit()

    # Student sees only their own claims, newest first
    my_resp = client.get("/api/v1/claims/my", headers=student_headers)
    assert my_resp.status_code == 200
    assert [c["claimant_name"] for c in my_resp.json()] == [
        "Student Newer",
        "Student Older",
    ]

    # Status filter works on /claims/my
    filtered = client.get(
        "/api/v1/claims/my",
        params={"status": "REJECTED"},
        headers=student_headers,
    )
    assert filtered.status_code == 200
    assert [c["claimant_name"] for c in filtered.json()] == ["Student Older"]

    # Staff can also use /claims/my to see only their own claims
    staff_my = client.get("/api/v1/claims/my", headers=staff_headers)
    assert staff_my.status_code == 200
    assert [c["claimant_name"] for c in staff_my.json()] == ["Other User Claim"]
