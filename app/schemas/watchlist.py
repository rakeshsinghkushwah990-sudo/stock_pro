from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.core.config import INDIA_TIME


class WatchlistAdd(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    symbol: Annotated[str, StringConstraints(min_length=1, max_length=20, to_upper=True)]


class WatchlistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    company_name: str
    added_at: Annotated[datetime, AfterValidator(lambda value: value.astimezone(INDIA_TIME))]
