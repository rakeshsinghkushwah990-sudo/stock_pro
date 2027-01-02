import logging
from decimal import Decimal

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.stock import Stock
from app.schemas.alert import AlertCreate, AlertType, AlertUpdate
from app.services.breeze import BreezeError, BreezeSecretMissing, BreezeSessionError, QuoteNotFound, get_quote
from app.services.stock_codes import SymbolNotFound, find_stock_code
from app.services.watchlist import StockNotFound

logger = logging.getLogger("uvicorn.error")

CONDITION_FIELDS = ("stock_id", "price", "alert_type")


class AlertNotFound(LookupError):
    pass


def list_alerts(
    db: Session, stock_id: int | None = None, alert_type: AlertType | None = None, is_active: bool | None = None
) -> list[Alert]:
    """Return matching alerts, newest first. Stock details come from the same query."""
    query = select(Alert).order_by(Alert.id.desc())
    if stock_id is not None:
        query = query.where(Alert.stock_id == stock_id)
    if alert_type is not None:
        query = query.where(Alert.alert_type == alert_type)
    if is_active is not None:
        query = query.where(Alert.is_active == is_active)
    return list(db.scalars(query))


def get_alert(db: Session, alert_id: int) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise AlertNotFound
    return alert


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        # The input is already validated, so only the link to the stock can be wrong.
        db.rollback()
        raise StockNotFound from error


def create_alert(db: Session, data: AlertCreate) -> Alert:
    alert = Alert(**data.model_dump())
    db.add(alert)
    _commit(db)
    return alert


def update_alert(db: Session, alert_id: int, data: AlertUpdate) -> Alert:
    # Locked so that a price check running now cannot trigger it halfway through.
    alert = db.get(Alert, alert_id, with_for_update={"of": Alert})
    if alert is None:
        raise AlertNotFound
    changes = data.model_dump(exclude_unset=True)
    conditions_changed = any(
        field in changes and changes[field] != getattr(alert, field) for field in CONDITION_FIELDS
    )
    if alert.is_triggered and (conditions_changed or changes.get("is_active")):
        # Triggering switched the alert off, so switch it back on unless told otherwise.
        alert.is_triggered = False
        alert.is_active = True
    for field, value in changes.items():
        setattr(alert, field, value)
    _commit(db)
    return alert


def delete_alert(db: Session, alert_id: int) -> None:
    db.delete(get_alert(db, alert_id))
    db.commit()


def _trigger_reached(db: Session, stock_id: int, current_price: Decimal) -> list[int]:
    """Trigger this stock's alerts that the price has reached, and return their ids.

    Finding and updating them in one statement means that two checks running at the
    same time cannot trigger the same alert twice.
    """
    ids = db.scalars(
        update(Alert)
        .where(
            Alert.stock_id == stock_id,
            Alert.is_active,
            ~Alert.is_triggered,
            or_(
                and_(Alert.alert_type == "ABOVE", Alert.price <= current_price),
                and_(Alert.alert_type == "BELOW", Alert.price >= current_price),
            ),
        )
        .values(is_triggered=True, is_active=False)
        .returning(Alert.id)
        .execution_options(synchronize_session=False)
    ).all()
    db.commit()
    return list(ids)


def check_alerts(db: Session) -> dict:
    """Compare active alerts with the latest prices, using one quote per stock."""
    stocks = db.execute(
        select(Stock.id, Stock.symbol)
        .where(Stock.id.in_(select(Alert.stock_id).where(Alert.is_active, ~Alert.is_triggered)))
        .order_by(Stock.symbol)
    ).all()

    triggered_ids: list[int] = []
    failed: list[dict[str, str]] = []
    for stock_id, symbol in stocks:
        try:
            quote = get_quote(db, find_stock_code(symbol)["stock_code"])
        except (BreezeSecretMissing, BreezeSessionError):
            # Every other stock would fail in the same way.
            raise
        except (SymbolNotFound, QuoteNotFound, BreezeError) as error:
            logger.warning("Could not check alerts for %s: %s", symbol, error)
            failed.append({"symbol": symbol, "reason": str(error)})
            continue
        if quote["last_price"] <= 0:
            # Breeze sends 0 when there is no price, which would trigger every BELOW alert.
            failed.append({"symbol": symbol, "reason": "No price available yet"})
            continue
        triggered_ids += _trigger_reached(db, stock_id, Decimal(str(quote["last_price"])))

    triggered = (
        list(db.scalars(select(Alert).where(Alert.id.in_(triggered_ids)).order_by(Alert.id))) if triggered_ids else []
    )
    return {"stocks_checked": len(stocks) - len(failed), "triggered": triggered, "failed": failed}
