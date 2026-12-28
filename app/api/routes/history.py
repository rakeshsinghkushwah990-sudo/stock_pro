import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.breeze import BreezeError, BreezeSessionError, Interval, PeriodTooLong, get_price_history
from app.services.stock_codes import SymbolNotFound, find_stock_code

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/history", tags=["Price history"])


@router.get("")
def get_history(
    period: Annotated[
        str, Query(pattern=r"^[1-9][0-9]{0,3} ?(day|days)$", description="Trading days up to today, e.g. 1day or 100days")
    ],
    db: Annotated[Session, Depends(get_db)],
    symbol: Annotated[str | None, Query(min_length=1, max_length=20, description="NSE symbol, e.g. RELIANCE")] = None,
    stock_code: Annotated[
        str | None,
        Query(pattern=r"^[A-Za-z0-9&-]{1,20}$", description="Breeze's own code, e.g. RELIND. Use instead of symbol"),
    ] = None,
    interval: Interval = "1day",
) -> dict:
    """Past NSE prices for one stock, from ICICI Direct's Breeze API."""
    if (symbol is None) == (stock_code is None):
        raise HTTPException(status_code=422, detail="Give either symbol or stock_code")
    days = int(period.removesuffix("s").removesuffix("day"))
    try:
        stock_code = find_stock_code(symbol)["stock_code"] if symbol is not None else stock_code.upper()
        candles = get_price_history(db, stock_code, interval, days)
    except SymbolNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PeriodTooLong as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except BreezeSessionError as error:
        logger.error("Breeze session needed: %s", error)
        raise HTTPException(status_code=503, detail="Breeze session is missing or expired. Send a new one to POST /api/breeze/session") from error
    except BreezeError as error:
        logger.error("Breeze request failed: %s", error)
        raise HTTPException(status_code=502, detail="Could not get prices from Breeze. If this continues, send a new session to POST /api/breeze/session") from error
    return {
        "stock_code": stock_code,
        "period": period,
        "interval": interval,
        "candles": candles,
    }
