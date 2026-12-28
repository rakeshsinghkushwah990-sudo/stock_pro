import logging
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.breeze import BreezeError, BreezeLoginRequired, DateRangeError, Interval, get_price_history

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/history", tags=["Price history"])


@router.get("")
def get_history(
    stock_code: Annotated[
        str,
        Query(pattern=r"^[A-Za-z0-9&-]{1,20}$", description="ICICI's own code, e.g. TCS, or RELIND for Reliance"),
    ],
    from_date: date,
    to_date: date,
    db: Annotated[Session, Depends(get_db)],
    interval: Interval = "1day",
) -> dict:
    """Past NSE prices for one stock, from ICICI Direct's Breeze API."""
    stock_code = stock_code.upper()
    try:
        candles = get_price_history(db, stock_code, interval, from_date, to_date)
    except DateRangeError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except BreezeLoginRequired as error:
        logger.error("Breeze login needed: %s", error)
        raise HTTPException(status_code=503, detail="Breeze login needed: open /api/breeze/login") from error
    except BreezeError as error:
        logger.error("Breeze request failed: %s", error)
        raise HTTPException(status_code=502, detail="Could not get prices from Breeze. If this continues, log in again at /api/breeze/login") from error
    return {
        "stock_code": stock_code,
        "interval": interval,
        "from_date": from_date,
        "to_date": to_date,
        "candles": candles,
    }
