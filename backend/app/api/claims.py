"""API routes for item claims."""

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_staff
from app.db.session import get_db
from app.models.claim import Claim, ClaimStatus
from app.models.item import Item, ItemStatus, ItemType
from app.models.user import User
from app.schemas.claim import ClaimCreate, ClaimResponse, ClaimReview

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Claims"])


@router.post(
    "/items/{item_id}/claims",
    response_model=ClaimResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Submit a claim for a found item",
    description=(
        "Submit a new claim for an existing item report. "
        "Claims are only accepted for `FOUND` items with status `OPEN`, "
        "and new claims start in `PENDING` status."
    ),
    responses={
        http_status.HTTP_201_CREATED: {"description": "Claim submitted successfully"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Item not found"},
        http_status.HTTP_409_CONFLICT: {
            "description": "Item is not eligible for claims"
        },
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while submitting the claim"
        },
    },
)
def submit_claim(
    item_id: uuid.UUID,
    payload: ClaimCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Claim:
    """Create a PENDING claim for an OPEN FOUND item."""
    try:
        item = db.get(Item, item_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve item %s for claim: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not submit claim",
        ) from error

    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )

    if item.item_type is not ItemType.FOUND:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Claims can only be submitted for FOUND items.",
        )

    if item.status is not ItemStatus.OPEN:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"Cannot submit claim for item with status '{item.status.value}'.",
        )

    claim = Claim(
        item_id=item.id,
        claimant_user_id=current_user.id,
        claimant_name=payload.claimant_name,
        claimant_contact=payload.claimant_contact,
        proof_description=payload.proof_description,
    )

    try:
        db.add(claim)
        db.commit()
        db.refresh(claim)
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to create claim for item %s: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not submit claim",
        ) from error

    return claim


@router.get(
    "/items/{item_id}/claims",
    response_model=list[ClaimResponse],
    status_code=http_status.HTTP_200_OK,
    summary="List claims for a specific item",
    description=(
        "Retrieve claims submitted for a specific item, ordered from newest to oldest. "
        "Optionally filter by `status` (`PENDING`, `APPROVED`, or `REJECTED`)."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "List of matching claims"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Item not found"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while retrieving claims"
        },
    },
)
def list_item_claims(
    item_id: uuid.UUID,
    status: ClaimStatus | None = Query(
        default=None,
        description="Filter claims by status (`PENDING`, `APPROVED`, or `REJECTED`).",
    ),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> list[Claim]:
    """Retrieve claims belonging to a specific item, ordered newest first."""
    try:
        item = db.get(Item, item_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve item %s for listing claims: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve claims",
        ) from error

    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )

    stmt = select(Claim).where(Claim.item_id == item_id)
    if status is not None:
        stmt = stmt.where(Claim.status == status)
    stmt = stmt.order_by(Claim.created_at.desc())

    try:
        return list(db.scalars(stmt).all())
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve claims for item %s: %s", item_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve claims",
        ) from error


@router.get(
    "/claims",
    response_model=list[ClaimResponse],
    status_code=http_status.HTTP_200_OK,
    summary="List all claims (reviewer queue)",
    description=(
        "Retrieve claims across all items ordered from newest to oldest. "
        "Optionally filter by `status` (`PENDING`, `APPROVED`, or `REJECTED`). "
        "Note: Local-prototype stage without authentication; this reviewer "
        "endpoint must be protected with authentication/RBAC before production use."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "List of matching claims"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while retrieving claims"
        },
    },
)
def list_claims(
    status: ClaimStatus | None = Query(
        default=None,
        description="Filter claims by status (`PENDING`, `APPROVED`, or `REJECTED`).",
    ),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> list[Claim]:
    """Retrieve all claims ordered newest first (local-prototype reviewer queue)."""
    stmt = select(Claim)
    if status is not None:
        stmt = stmt.where(Claim.status == status)
    stmt = stmt.order_by(Claim.created_at.desc())

    try:
        return list(db.scalars(stmt).all())
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve claims queue: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve claims",
        ) from error


@router.get(
    "/claims/my",
    response_model=list[ClaimResponse],
    status_code=http_status.HTTP_200_OK,
    summary="List claims submitted by the current user",
    description=(
        "Retrieve claims submitted by the currently authenticated user, ordered "
        "from newest to oldest. Optionally filter by `status`."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "List of the user's claims"},
        http_status.HTTP_401_UNAUTHORIZED: {"description": "Missing or invalid token"},
        http_status.HTTP_403_FORBIDDEN: {"description": "User account is inactive"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while retrieving claims"
        },
    },
)
def list_my_claims(
    status: ClaimStatus | None = Query(
        default=None,
        description="Filter claims by status (`PENDING`, `APPROVED`, or `REJECTED`).",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Claim]:
    """Retrieve claims belonging to the authenticated user, ordered newest first."""
    stmt = select(Claim).where(
        Claim.claimant_user_id.is_not(None),
        Claim.claimant_user_id == current_user.id,
    )
    if status is not None:
        stmt = stmt.where(Claim.status == status)
    stmt = stmt.order_by(Claim.created_at.desc())

    try:
        return list(db.scalars(stmt).all())
    except SQLAlchemyError as error:
        logger.error(
            "Failed to retrieve claims for user %s: %s", current_user.id, error
        )
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve claims",
        ) from error


@router.patch(
    "/claims/{claim_id}/review",
    response_model=ClaimResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Approve or reject a pending claim",
    description=(
        "Review a `PENDING` claim (`APPROVED` or `REJECTED`). "
        "Approving a claim atomically transitions the item from `OPEN` to `CLAIMED` "
        "and automatically rejects any other `PENDING` claims for the same item. "
        "Note: Local-prototype stage without authentication; this reviewer "
        "endpoint must be protected with authentication/RBAC before production use."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "Claim reviewed successfully"},
        http_status.HTTP_404_NOT_FOUND: {"description": "Claim not found"},
        http_status.HTTP_409_CONFLICT: {
            "description": "Claim is not pending or item is not open for approval"
        },
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while reviewing the claim"
        },
    },
)
def review_claim(
    claim_id: uuid.UUID,
    payload: ClaimReview,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> Claim:
    """Approve or reject a PENDING claim (local-prototype reviewer endpoint)."""
    try:
        claim = db.get(Claim, claim_id)
    except SQLAlchemyError as error:
        logger.error("Failed to retrieve claim %s for review: %s", claim_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not review claim",
        ) from error

    if claim is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        )

    if claim.status is not ClaimStatus.PENDING:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"Cannot review claim with status '{claim.status.value}'.",
        )

    now = datetime.now(timezone.utc)

    if payload.status is ClaimStatus.REJECTED:
        claim.status = ClaimStatus.REJECTED
        claim.reviewed_at = now
        if payload.reviewer_note is not None:
            claim.reviewer_note = payload.reviewer_note

        try:
            db.commit()
            db.refresh(claim)
        except SQLAlchemyError as error:
            db.rollback()
            logger.error("Failed to reject claim %s: %s", claim_id, error)
            raise HTTPException(
                status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not review claim",
            ) from error

        return claim

    # Approval path: lock the parent item row (on dialects supporting FOR UPDATE)
    # and re-check item and claim state atomically in one transaction.
    try:
        item = db.scalar(
            select(Item).where(Item.id == claim.item_id).with_for_update()
        )
        locked_claim = db.scalar(
            select(Claim).where(Claim.id == claim_id).with_for_update()
        )

        if locked_claim is None:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Claim not found",
            )

        if locked_claim.status is not ClaimStatus.PENDING:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail=f"Cannot review claim with status '{locked_claim.status.value}'.",
            )

        if item is None or item.status is not ItemStatus.OPEN:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Item must exist and have status OPEN to approve a claim.",
            )

        locked_claim.status = ClaimStatus.APPROVED
        locked_claim.reviewed_at = now
        if payload.reviewer_note is not None:
            locked_claim.reviewer_note = payload.reviewer_note

        item.status = ItemStatus.CLAIMED

        other_pending_claims = db.scalars(
            select(Claim).where(
                Claim.item_id == item.id,
                Claim.id != locked_claim.id,
                Claim.status == ClaimStatus.PENDING,
            )
        ).all()
        for other_claim in other_pending_claims:
            other_claim.status = ClaimStatus.REJECTED
            other_claim.reviewed_at = now
            if not other_claim.reviewer_note:
                other_claim.reviewer_note = (
                    "Automatically rejected because another claim for this item was approved."
                )

        db.commit()
        db.refresh(locked_claim)
    except HTTPException:
        raise
    except IntegrityError as error:
        db.rollback()
        logger.warning(
            "Conflict while approving claim %s for item %s: %s",
            claim_id,
            claim.item_id,
            error,
        )
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Another claim has already been approved for this item.",
        ) from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to approve claim %s: %s", claim_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not review claim",
        ) from error

    return locked_claim
