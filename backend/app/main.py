"""AIU FindIt API - application entry point."""

import logging

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import router as auth_router
from app.api.claims import router as claims_router
from app.api.items import router as items_router
from app.api.uploads import router as uploads_router
from app.core.config import settings
from app.db.session import get_db

logger = logging.getLogger(__name__)

app = FastAPI(
    title="AIU FindIt API",
    description=(
        "Backend API for AIU FindIt, the campus lost-and-found platform. "
        "It will allow students and staff to report lost and found items, "
        "search for items, submit and review claims, and mark items as returned."
    ),
    version="0.1.0",
    debug=settings.debug,
)

# Allow the React frontend to call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(items_router, prefix="/api/v1")
app.include_router(claims_router, prefix="/api/v1")
app.include_router(uploads_router, prefix="/api/v1")


@app.get("/", tags=["General"])
def read_root() -> dict:
    """Return a simple welcome message."""
    return {"message": "Welcome to the AIU FindIt API"}


@app.get("/health", tags=["General"])
def health_check() -> dict:
    """Return the health status of the API."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
    }


@app.get("/db-health", tags=["General"])
def db_health_check(db: Session = Depends(get_db)) -> dict:
    """Check that the API can reach the PostgreSQL database.

    Returns HTTP 200 if `SELECT 1` succeeds, otherwise HTTP 503.
    The session is closed automatically by the `get_db` dependency.
    """
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        # Log the details on the server, but do not expose them to the client.
        logger.error("Database health check failed: %s", error)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from error

    return {"status": "ok", "database": "reachable"}
