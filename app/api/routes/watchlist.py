from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.watchlist import WatchlistItem
from app.schemas.watchlist import WatchlistAdd, WatchlistRead
from app.services.watchlist import (
    AlreadyInWatchlist,
    NotInWatchlist,
    StockNotFound,
    add_to_watchlist,
    list_watchlist,
    remove_from_watchlist,
)

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])


@router.get("", response_model=list[WatchlistRead])
def get_watchlist(db: Annotated[Session, Depends(get_db)]) -> list[WatchlistItem]:
    """List the watchlist, newest first."""
    return list_watchlist(db)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=WatchlistRead)
def add_stock_to_watchlist(data: WatchlistAdd, db: Annotated[Session, Depends(get_db)]) -> WatchlistItem:
    """Add one of your saved stocks by its symbol. The added date is set automatically."""
    try:
        return add_to_watchlist(db, data.symbol)
    except StockNotFound as error:
        raise HTTPException(
            status_code=404, detail=f"{data.symbol} is not in your stocks. Add it with POST /api/stocks first"
        ) from error
    except AlreadyInWatchlist as error:
        raise HTTPException(status_code=409, detail=f"{data.symbol} is already in the watchlist") from error


@router.delete("/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def remove_stock_from_watchlist(symbol: str, db: Annotated[Session, Depends(get_db)]) -> None:
    """Remove one stock from the watchlist."""
    try:
        remove_from_watchlist(db, symbol)
    except NotInWatchlist as error:
        raise HTTPException(status_code=404, detail=f"{symbol.upper()} is not in the watchlist") from error
