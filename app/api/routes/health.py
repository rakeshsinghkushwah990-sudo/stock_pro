import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/db")
def check_database(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Check that the database can be reached."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        # The reason goes to the server terminal, not to the caller.
        logger.error("Database connection failed: %s", error)
        raise HTTPException(status_code=503, detail="Database is not reachable") from error
    return {"database": "connected"}
