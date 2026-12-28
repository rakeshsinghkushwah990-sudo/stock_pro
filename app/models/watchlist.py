from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.stock import Stock


class WatchlistItem(Base):
    """Only points to a stock; its symbol and name are read from the stocks table."""

    __tablename__ = "watchlist"

    stock_id: Mapped[int] = mapped_column(
        ForeignKey(Stock.id, ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    stock: Mapped[Stock] = relationship(lazy="joined", innerjoin=True)

    @property
    def symbol(self) -> str:
        return self.stock.symbol

    @property
    def company_name(self) -> str:
        return self.stock.name
