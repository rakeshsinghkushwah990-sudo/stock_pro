from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class StockCreate(BaseModel):
    """What the caller sends. Lengths match the columns in app/models/stock.py."""

    model_config = ConfigDict(str_strip_whitespace=True)

    symbol: Annotated[str, StringConstraints(min_length=1, max_length=20, to_upper=True)]
    name: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    sector: Annotated[str, StringConstraints(min_length=1, max_length=100)]


class StockRead(BaseModel):
    """What the API returns."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    name: str
    sector: str
