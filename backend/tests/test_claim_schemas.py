"""Unit tests for Claim Pydantic schemas."""

import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models.claim import Claim, ClaimStatus
from app.schemas import ClaimCreate, ClaimResponse, ClaimReview


def test_claim_create_strips_whitespace_and_rejects_server_fields() -> None:
    """ClaimCreate trims whitespace and does not expose server-managed fields."""
    payload = ClaimCreate(
        claimant_name="  Amina Ali  ",
        claimant_contact="  amina@aiu.edu  ",
        proof_description="  Has a blue keychain attached.  ",
    )

    assert payload.claimant_name == "Amina Ali"
    assert payload.claimant_contact == "amina@aiu.edu"
    assert payload.proof_description == "Has a blue keychain attached."
    for forbidden in ("id", "item_id", "status", "reviewer_note", "created_at", "reviewed_at"):
        assert not hasattr(payload, forbidden)


@pytest.mark.parametrize("field_name", ["claimant_name", "claimant_contact", "proof_description"])
def test_claim_create_rejects_blank_strings(field_name: str) -> None:
    """ClaimCreate rejects empty or whitespace-only required strings."""
    data = {
        "claimant_name": "Amina Ali",
        "claimant_contact": "amina@aiu.edu",
        "proof_description": "Blue keychain",
        field_name: "   ",
    }
    with pytest.raises(ValidationError):
        ClaimCreate(**data)


def test_claim_review_allows_approved_and_rejected_and_normalizes_note() -> None:
    """ClaimReview accepts APPROVED/REJECTED, strips notes, and turns empty notes into None."""
    approved = ClaimReview(status="APPROVED", reviewer_note="  Verified student ID  ")
    assert approved.status is ClaimStatus.APPROVED
    assert approved.reviewer_note == "Verified student ID"

    rejected = ClaimReview(status=ClaimStatus.REJECTED, reviewer_note="   ")
    assert rejected.status is ClaimStatus.REJECTED
    assert rejected.reviewer_note is None


@pytest.mark.parametrize("bad_status", ["PENDING", ClaimStatus.PENDING, "INVALID", None])
def test_claim_review_rejects_pending_and_invalid_decisions(bad_status) -> None:
    """ClaimReview rejects PENDING or arbitrary status values."""
    with pytest.raises(ValidationError):
        ClaimReview(status=bad_status)


def test_claim_response_from_orm_model() -> None:
    """ClaimResponse serializes an in-memory SQLAlchemy Claim instance."""
    now = datetime.now(timezone.utc)
    orm_claim = Claim(
        id=uuid.uuid4(),
        item_id=uuid.uuid4(),
        claimant_name="Amina Ali",
        claimant_contact="amina@aiu.edu",
        proof_description="Blue keychain",
        status=ClaimStatus.PENDING,
        reviewer_note=None,
        created_at=now,
        reviewed_at=None,
    )

    resp = ClaimResponse.model_validate(orm_claim)
    assert resp.id == orm_claim.id
    assert resp.item_id == orm_claim.item_id
    assert resp.status is ClaimStatus.PENDING
    assert resp.reviewer_note is None
    assert resp.reviewed_at is None
