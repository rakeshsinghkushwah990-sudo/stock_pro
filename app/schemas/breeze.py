from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class BreezeSessionCreate(BaseModel):
    """The API_Session value from the address bar after logging in to Breeze."""

    model_config = ConfigDict(str_strip_whitespace=True, coerce_numbers_to_str=True)

    session_id: Annotated[str, StringConstraints(min_length=1, max_length=200)]
