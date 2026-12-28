import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.services.breeze import BreezeError
from app.services.stock_codes import SymbolNotFound, find_stock_code

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/stock-code", tags=["Breeze"])


@router.get("")
def get_stock_code(
    symbol: Annotated[str, Query(min_length=1, max_length=20, description="NSE symbol, e.g. RELIANCE")],
) -> dict[str, str]:
    """Find Breeze's stock code and the NSE token for a symbol."""
    try:
        return find_stock_code(symbol)
    except SymbolNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except BreezeError as error:
        logger.error("Stock code lookup failed: %s", error)
        raise HTTPException(status_code=502, detail=str(error)) from error
