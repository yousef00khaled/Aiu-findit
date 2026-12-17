"""User model.

A User is a student or staff member of AIU who can use FindIt.
Authentication logic (password hashing, login, tokens) is added separately.
"""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, String, Uuid, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.claim import Claim
    from app.models.item import Item


class UserRole(str, enum.Enum):
    """Role of a user in the system."""

    STUDENT = "STUDENT"
    STAFF = "STAFF"


class User(Base):
    """An AIU FindIt user account."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)

    # Stored in lowercase by the (future) registration logic.
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )

    # Hashed password only. The plain-text password is never stored.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"),
        nullable=False,
        default=UserRole.STUDENT,
        server_default=UserRole.STUDENT.value,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    reported_items: Mapped[list["Item"]] = relationship(
        back_populates="created_by",
    )
    claims: Mapped[list["Claim"]] = relationship(
        back_populates="claimant_user",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role}>"
