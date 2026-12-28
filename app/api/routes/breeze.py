import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.breeze import BreezeSessionCreate
from app.services.breeze import BreezeError, BreezeSessionError, save_session

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/breeze", tags=["Breeze"])


@router.post("/session")
def set_breeze_session(data: BreezeSessionCreate, db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Save your Breeze session ID. Every Breeze request then uses it."""
    try:
        save_session(db, data.session_id)
    except BreezeSessionError as error:
        logger.error("Breeze session rejected: %s", error)
        raise HTTPException(status_code=400, detail=f"Breeze session not saved: {error}") from error
    except BreezeError as error:
        logger.error("Breeze request failed: %s", error)
        raise HTTPException(status_code=502, detail="Could not reach Breeze. Please try again.") from error
    return {"message": "Breeze session saved"}
