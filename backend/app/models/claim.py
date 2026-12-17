"""Claim model.

A Claim represents a request by a student or staff member to claim a Found item.
"""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.item import Item
    from app.models.user import User


class ClaimStatus(str, enum.Enum):
    """Review status of a claim."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class Claim(Base):
    """A claim submitted for an item report."""

    __tablename__ = "claims"
    __table_args__ = (
        Index(
            "uq_claims_one_approved_per_item",
            "item_id",
            unique=True,
            postgresql_where=text("status = 'APPROVED'"),
            sqlite_where=text("status = 'APPROVED'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    claimant_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    claimant_name: Mapped[str] = mapped_column(String(120), nullable=False)
    claimant_contact: Mapped[str] = mapped_column(String(200), nullable=False)
    proof_description: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[ClaimStatus] = mapped_column(
        Enum(ClaimStatus, name="claim_status"),
        nullable=False,
        default=ClaimStatus.PENDING,
        server_default=ClaimStatus.PENDING.value,
        index=True,
    )

    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    item: Mapped["Item"] = relationship(back_populates="claims")
    claimant_user: Mapped["User | None"] = relationship(back_populates="claims")

    def __repr__(self) -> str:
        return (
            f"<Claim id={self.id} item_id={self.item_id} "
            f"status={self.status}>"
        )
