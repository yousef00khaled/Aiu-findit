"""Pydantic schemas for Item requests and responses."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.item import ItemStatus, ItemType


class ItemCreate(BaseModel):
    """Schema for creating a new Lost or Found item report."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=150)
    description: str = Field(..., min_length=1)
    item_type: ItemType
    location: str = Field(..., min_length=1, max_length=200)
    event_date: date
    image_key: str | None = Field(default=None, max_length=1024)


class ItemUpdate(BaseModel):
    """Schema for partially updating an existing item report."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, min_length=1)
    location: str | None = Field(default=None, min_length=1, max_length=200)
    event_date: date | None = None
    image_key: str | None = Field(default=None, max_length=1024)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "ItemUpdate":
        """Reject explicit null values for required database columns."""
        for field_name in ("title", "description", "location", "event_date"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"'{field_name}' cannot be null")
        return self


class ItemStatusUpdate(BaseModel):
    """Schema for updating an item's workflow status."""

    status: ItemStatus


class ItemResponse(BaseModel):
    """Schema for returning an item in API responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    item_type: ItemType
    location: str
    event_date: date
    image_key: str | None
    image_url: str | None = None
    status: ItemStatus
    created_at: datetime
