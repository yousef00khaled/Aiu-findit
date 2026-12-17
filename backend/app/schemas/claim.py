"""Pydantic schemas for Claim requests and responses."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.claim import ClaimStatus


class ClaimCreate(BaseModel):
    """Schema for submitting a claim on a found item."""

    model_config = ConfigDict(str_strip_whitespace=True)

    claimant_name: str = Field(..., min_length=1, max_length=120)
    claimant_contact: str = Field(..., min_length=1, max_length=200)
    proof_description: str = Field(..., min_length=1)


class ClaimReview(BaseModel):
    """Schema for approving or rejecting a pending claim."""

    model_config = ConfigDict(str_strip_whitespace=True)

    status: Literal[ClaimStatus.APPROVED, ClaimStatus.REJECTED]
    reviewer_note: str | None = Field(default=None, max_length=1000)

    @field_validator("reviewer_note", mode="after")
    @classmethod
    def empty_note_to_none(cls, value: str | None) -> str | None:
        """Normalize an empty reviewer_note to None."""
        if value == "":
            return None
        return value


class ClaimResponse(BaseModel):
    """Schema for returning a claim in API responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_id: uuid.UUID
    claimant_name: str
    claimant_contact: str
    proof_description: str
    status: ClaimStatus
    reviewer_note: str | None
    created_at: datetime
    reviewed_at: datetime | None
