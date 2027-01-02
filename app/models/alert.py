from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Identity, Numeric, String, false, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.stock import Stock


class Alert(Base):
    """A target price for a stock. It triggers once, then becomes inactive."""

    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("price > 0", name="alerts_price_check"),
        CheckConstraint("alert_type IN ('ABOVE', 'BELOW')", name="alerts_alert_type_check"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey(Stock.id, ondelete="CASCADE"), index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    alert_type: Mapped[str] = mapped_column(String(5))
    is_triggered: Mapped[bool] = mapped_column(Boolean, server_default=false())
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    stock: Mapped[Stock] = relationship(lazy="joined", innerjoin=True)

    @property
    def symbol(self) -> str:
        return self.stock.symbol

    @property
    def company_name(self) -> str:
        return self.stock.name
