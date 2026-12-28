from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.stock import Stock
from app.schemas.stock import StockCreate, StockRead
from app.services.stock import StockAlreadyExists, add_stock

router = APIRouter(prefix="/stocks", tags=["Stocks"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=StockRead)
def create_stock(data: StockCreate, db: Annotated[Session, Depends(get_db)]) -> Stock:
    """Add one stock."""
    try:
        return add_stock(db, data)
    except StockAlreadyExists as error:
        raise HTTPException(status_code=409, detail=f"Stock {data.symbol} already exists") from error
