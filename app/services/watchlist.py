from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.stock import Stock
from app.models.watchlist import WatchlistItem


class StockNotFound(LookupError):
    pass


class AlreadyInWatchlist(Exception):
    pass


class NotInWatchlist(LookupError):
    pass


def list_watchlist(db: Session) -> list[WatchlistItem]:
    return list(db.scalars(select(WatchlistItem).order_by(WatchlistItem.added_at.desc(), WatchlistItem.stock_id)))


def add_to_watchlist(db: Session, symbol: str) -> WatchlistItem:
    stock = db.scalar(select(Stock).where(Stock.symbol == symbol))
    if stock is None:
        raise StockNotFound
    item = WatchlistItem(stock_id=stock.id)
    db.add(item)
    try:
        db.commit()
    except IntegrityError as error:
        # The stock id is the primary key, so the database rejects duplicates.
        db.rollback()
        raise AlreadyInWatchlist from error
    return item


def remove_from_watchlist(db: Session, symbol: str) -> None:
    item = db.scalar(select(WatchlistItem).join(Stock).where(Stock.symbol == symbol.strip().upper()))
    if item is None:
        raise NotInWatchlist
    db.delete(item)
    db.commit()
