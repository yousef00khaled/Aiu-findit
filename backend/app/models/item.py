"""Item model.

An Item represents a single Lost or Found report on campus.
"""

import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.claim import Claim
    from app.models.user import User


class ItemType(str, enum.Enum):
    """Whether the item was reported as lost or as found."""

    LOST = "LOST"
    FOUND = "FOUND"


class ItemStatus(str, enum.Enum):
    """Current stage of the item in the lost-and-found process."""

    OPEN = "OPEN"          # Reported and visible in searches
    CLAIMED = "CLAIMED"    # A claim for this item is in progress
    RETURNED = "RETURNED"  # Handed back to the owner


class Item(Base):
    """A Lost or Found item report."""

    __tablename__ = "items"

    # Unique identifier, generated in Python when the object is created.
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    # Short title, e.g. "Black backpack".
    title: Mapped[str] = mapped_column(String(150), nullable=False)

    # Longer free-text description of the item.
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # LOST or FOUND (stored as a PostgreSQL enum type named "item_type").
    item_type: Mapped[ItemType] = mapped_column(
        Enum(ItemType, name="item_type"),
        nullable=False,
        index=True,
    )

    # Where the item was lost or found, e.g. "Library, 2nd floor".
    location: Mapped[str] = mapped_column(String(200), nullable=False)

    # The date the item was lost or found (not the date it was reported).
    event_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Key (path) of the image in Amazon S3, e.g. "items/<uuid>.jpg".
    # The image file itself is stored in S3, not in the database.
    # S3 object keys can be up to 1024 bytes long.
    image_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # OPEN, CLAIMED, or RETURNED. New items start as OPEN.
    status: Mapped[ItemStatus] = mapped_column(
        Enum(ItemStatus, name="item_status"),
        nullable=False,
        default=ItemStatus.OPEN,
        server_default=ItemStatus.OPEN.value,
        index=True,
    )

    # When the record was created. Set automatically by PostgreSQL.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_by: Mapped["User | None"] = relationship(
        back_populates="reported_items",
    )

    claims: Mapped[list["Claim"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<Item id={self.id} title={self.title!r} "
            f"type={self.item_type} status={self.status}>"
        )
