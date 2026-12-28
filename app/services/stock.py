from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.stock import Stock
from app.schemas.stock import StockCreate


class StockAlreadyExists(Exception):
    pass


def list_stocks(db: Session) -> list[Stock]:
    return list(db.scalars(select(Stock).order_by(Stock.symbol)))


def add_stock(db: Session, data: StockCreate) -> Stock:
    stock = Stock(**data.model_dump())
    db.add(stock)
    try:
        db.commit()
    except IntegrityError as error:
        # The symbol is the primary key, so the database rejects duplicates.
        db.rollback()
        raise StockAlreadyExists from error
    return stock
