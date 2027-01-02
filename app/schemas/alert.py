from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.core.config import INDIA_TIME

AlertType = Literal["ABOVE", "BELOW"]
# Ids are Postgres integers; larger numbers would make the query fail.
RowId = Annotated[int, Field(gt=0, le=2_147_483_647)]
# Matches the column in app/models/alert.py.
TargetPrice = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
IndiaDatetime = Annotated[datetime, AfterValidator(lambda value: value.astimezone(INDIA_TIME))]


class AlertCreate(BaseModel):
    stock_id: RowId
    price: TargetPrice
    alert_type: AlertType


class AlertUpdate(BaseModel):
    """Send only the fields to change. They can be left out, but not set to null."""

    stock_id: RowId = None
    price: TargetPrice = None
    alert_type: AlertType = None
    is_active: bool = None

    @model_validator(mode="after")
    def check_not_empty(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Give at least one of stock_id, price, alert_type or is_active")
        return self


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_id: int
    symbol: str
    company_name: str
    price: float
    alert_type: AlertType
    is_triggered: bool
    is_active: bool
    created_at: IndiaDatetime
    updated_at: IndiaDatetime


class AlertCheckFailure(BaseModel):
    symbol: str
    reason: str


class AlertCheckResult(BaseModel):
    stocks_checked: int
    triggered: list[AlertRead]
    # Stocks whose price could not be read; their alerts stay active.
    failed: list[AlertCheckFailure]
