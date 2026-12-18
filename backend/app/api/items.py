"""API routes for Lost and Found items."""

import logging
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_staff
from app.db.session import get_db
from app.models.claim import Claim, ClaimStatus
from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User
from app.schemas.item import ItemCreate, ItemResponse, ItemStatusUpdate, ItemUpdate
from app.services.s3_service import (
    S3ConfigurationError,
    S3OperationError,
    generate_presigned_get_url,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/items", tags=["Items"])

ALLOWED_STATUS_TRANSITIONS: dict[ItemStatus, set[ItemStatus]] = {
    ItemStatus.OPEN: set(),  # OPEN -> CLAIMED happens only via claim approval
    ItemStatus.CLAIMED: {ItemStatus.RETURNED},
    ItemStatus.RETURNED: set(),
}

_IMAGE_KEY_RE = re.compile(
    r"^items/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp)$"
)


def _validate_owned_image_key(
    image_key: str,
    allowed_owner_ids: set[uuid.UUID],
) -> None:
    """Ensure image_key matches server-generated S3 format and belongs to an allowed user."""
    match = _IMAGE_KEY_RE.match(image_key)
    if match is None:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid image_key format.",
        )
    key_owner_id = uuid.UUID(match.group(1))
    if key_owner_id not in allowed_owner_ids:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="You cannot attach an image uploaded by another user.",
        )


def _serialize_item(item: Item) -> ItemResponse:
    """Serialize an Item ORM model and attach a short-lived presigned image URL if needed."""
    image_url: str | None = None
    if item.image_key:
        try:
            image_url = generate_presigned_get_url(item.image_key)
        except (S3ConfigurationError, S3OperationError, ValueError) as error:
            logger.warning(
                "Could not generate presigned image URL for item %s (%s).",
                item.id,
                type(error).__name__,
            )

    response = ItemResponse.model_validate(item)
    return response.model_copy(update={"image_url": image_url})


@router.post(
    "",
    response_model=ItemResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Create a Lost or Found item report",
    description=(
        "Create a new Lost or Found item report and store it in PostgreSQL. "
        "The item status defaults to `OPEN`, and `id` and `created_at` are "
        "generated on the server."
    ),
    responses={
        http_status.HTTP_201_CREATED: {"description": "Item created successfully"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while creating the item"
        },
    },
)
def create_item(
    payload: ItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItemResponse:
    """Persist a new Lost or Found item report in PostgreSQL."""
    if payload.image_key is not None:
        _validate_owned_image_key(payload.image_key, {current_user.id})

    item = Item(
        title=payload.title,
        description=payload.description,
        item_type=payload.item_type,
        location=payload.location,
        event_date=payload.event_date,
        image_key=payload.image_key,
        created_by_user_id=current_user.id,
    )

    try:
        db.add(item)
        db.commit()
        db.refresh(item)
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to create item in database: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create item",
        ) from error

    return _serialize_item(item)


@router.get(
    "",
    response_model=list[ItemResponse],
    status_code=http_status.HTTP_200_OK,
    summary="List Lost and Found item reports",
    description=(
        "Retrieve Lost and Found item reports ordered from newest to oldest. "
        "Optionally filter by `item_type` and/or `status`."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "List of matching items"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while retrieving items"
        },
    },
)
def list_items(
    item_type: ItemType | None = Query(
        default=None,
        description="Filter items by report type (`LOST` or `FOUND`).",
    ),
    status: ItemStatus | None = Query(
        default=None,
        description="Filter items by current status (`OPEN`, `CLAIMED`, or `RETURNED`).",
    ),
    db: Session = Depends(get_db),
) -> list[ItemResponse]:
    """Retrieve item reports from PostgreSQL, ordered by newest first."""
    stmt = select(Item)

    if item_type is not None:
        stmt = stmt.where(Item.item_type == item_type)
    if status is not None:
        stmt = stmt.where(Item.status == status)

    stmt = stmt.order_by(Item.created_at.desc())

    try:
        items = list(db.scalars(stmt).all())
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve items from database: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve items",
        ) from error

    return [_serialize_item(item) for item in items]


@router.get(
    "/{item_id}",
    response_model=ItemResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Get a single Lost or Found item report",
    description="Retrieve a single Lost or Found item report by its UUID.",
    responses={
        http_status.HTTP_200_OK: {"description": "Item found"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Item not found"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while retrieving the item"
        },
    },
)
def get_item(
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ItemResponse:
    """Retrieve a single item report by its UUID."""
    try:
        item = db.get(Item, item_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve item %s from database: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve item",
        ) from error

    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )

    return _serialize_item(item)


@router.patch(
    "/{item_id}",
    response_model=ItemResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Partially update a Lost or Found item report",
    description=(
        "Update one or more editable fields (`title`, `description`, `location`, "
        "`event_date`, `image_key`) of an existing item report. "
        "Fields `id`, `item_type`, `status`, and `created_at` cannot be modified here."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "Item updated successfully"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Item not found"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while updating the item"
        },
    },
)
def update_item(
    item_id: uuid.UUID,
    payload: ItemUpdate,
    db: Session = Depends(get_db),
    staff_user: User = Depends(require_staff),
) -> ItemResponse:
    """Partially update an existing item report in PostgreSQL."""
    try:
        item = db.get(Item, item_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve item %s for update: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update item",
        ) from error

    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "image_key" in updates and updates["image_key"] is not None:
        allowed_owners = {staff_user.id}
        if item.created_by_user_id is not None:
            allowed_owners.add(item.created_by_user_id)
        _validate_owned_image_key(updates["image_key"], allowed_owners)

    for field_name, value in updates.items():
        setattr(item, field_name, value)

    try:
        db.commit()
        db.refresh(item)
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to update item %s in database: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update item",
        ) from error

    return _serialize_item(item)


@router.patch(
    "/{item_id}/status",
    response_model=ItemResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Update the workflow status of an item report",
    description=(
        "Transition an item from `CLAIMED` to `RETURNED` once an approved claim "
        "has been handed over. Direct `OPEN` -> `CLAIMED` transitions are rejected; "
        "items become `CLAIMED` when a claim is approved."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "Item status updated successfully"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Item not found"},
        http_status.HTTP_409_CONFLICT: {"description": "Invalid status transition"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while updating item status"
        },
    },
)
def update_item_status(
    item_id: uuid.UUID,
    payload: ItemStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> ItemResponse:
    """Update an item's status if the transition and claim rules are satisfied."""
    try:
        item = db.get(Item, item_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve item %s for status update: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update item status",
        ) from error

    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )

    allowed_targets = ALLOWED_STATUS_TRANSITIONS.get(item.status, set())
    if payload.status not in allowed_targets:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=(
                f"Invalid status transition from '{item.status.value}' "
                f"to '{payload.status.value}'."
            ),
        )

    if item.status is ItemStatus.CLAIMED and payload.status is ItemStatus.RETURNED:
        try:
            approved_claim_id = db.scalar(
                select(Claim.id).where(
                    Claim.item_id == item.id,
                    Claim.status == ClaimStatus.APPROVED,
                )
            )
        except SQLAlchemyError as error:
            logger.error(
                "Failed to verify approved claim for item %s: %s", item_id, error
            )
            raise HTTPException(
                status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not update item status",
            ) from error

        if approved_claim_id is None:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Cannot mark item as RETURNED without an approved claim.",
            )

    item.status = payload.status

    try:
        db.commit()
        db.refresh(item)
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to update status for item %s in database: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update item status",
        ) from error

    return _serialize_item(item)
