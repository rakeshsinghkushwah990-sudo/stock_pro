import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.quote import QuoteRead
from app.services.breeze import BreezeError, BreezeSecretMissing, BreezeSessionError, QuoteNotFound, get_quote
from app.services.stock_codes import SymbolNotFound, find_stock_code

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/quote", tags=["Quotes"])


@router.get("", response_model=QuoteRead)
def get_stock_quote(
    db: Annotated[Session, Depends(get_db)],
    symbol: Annotated[str | None, Query(min_length=1, max_length=20, description="NSE symbol, e.g. RELIANCE")] = None,
    stock_code: Annotated[
        str | None,
        Query(pattern=r"^[A-Za-z0-9&-]{1,20}$", description="Breeze's own code, e.g. RELIND. Use instead of symbol"),
    ] = None,
) -> dict:
    """Latest NSE price for one stock, from ICICI Direct's Breeze API."""
    if (symbol is None) == (stock_code is None):
        raise HTTPException(status_code=422, detail="Give either symbol or stock_code")
    try:
        stock_code = find_stock_code(symbol)["stock_code"] if symbol is not None else stock_code.upper()
        return get_quote(db, stock_code)
    except (SymbolNotFound, QuoteNotFound) as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except BreezeSecretMissing as error:
        logger.error("Breeze quotes are not set up: %s", error)
        raise HTTPException(status_code=503, detail="Quotes are not set up. Add BREEZE_SECRET_KEY to the server settings") from error
    except BreezeSessionError as error:
        logger.error("Breeze session needed: %s", error)
        raise HTTPException(status_code=503, detail="Breeze session is missing or expired. Send a new one to POST /api/breeze/session") from error
    except BreezeError as error:
        logger.error("Breeze request failed: %s", error)
        raise HTTPException(status_code=502, detail="Could not get the quote from Breeze. If this continues, send a new session to POST /api/breeze/session") from error
