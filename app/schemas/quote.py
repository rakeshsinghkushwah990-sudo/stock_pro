from datetime import datetime

from pydantic import BaseModel


class QuoteRead(BaseModel):
    """The latest price of one stock."""

    stock_code: str
    exchange: str
    last_price: float
    # Indian time. Empty if the stock has not traded.
    last_traded_at: datetime | None
    change_percent: float
    open: float
    high: float
    low: float
    previous_close: float
    volume: int
    best_bid_price: float
    best_bid_quantity: int
    best_offer_price: float
    best_offer_quantity: int
    upper_circuit: float
    lower_circuit: float
