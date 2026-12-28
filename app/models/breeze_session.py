from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class BreezeSession(Base):
    """The latest Breeze session. There is only ever one row, with id 1."""

    __tablename__ = "breeze_session"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    session_token: Mapped[str] = mapped_column(String(500))
    logged_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
