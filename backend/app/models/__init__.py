"""Database models.

Importing models here makes sure they are registered on `Base.metadata`
whenever `app.models` is imported.
"""

from app.models.claim import Claim, ClaimStatus
from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User, UserRole

__all__ = [
    "Claim",
    "ClaimStatus",
    "Item",
    "ItemStatus",
    "ItemType",
    "User",
    "UserRole",
]
