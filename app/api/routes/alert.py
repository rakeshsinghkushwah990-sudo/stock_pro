import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.alert import Alert
from app.schemas.alert import AlertCheckResult, AlertCreate, AlertRead, AlertType, AlertUpdate, RowId
from app.services.alert import (
    AlertNotFound,
    check_alerts,
    create_alert,
    delete_alert,
    get_alert,
    list_alerts,
    update_alert,
)
from app.services.breeze import BreezeSecretMissing, BreezeSessionError
from app.services.watchlist import StockNotFound

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/alerts", tags=["Alerts"])


def _alert_not_found(alert_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Alert {alert_id} not found")


def _stock_not_found(stock_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Stock {stock_id} not found")


@router.get("", response_model=list[AlertRead])
def get_alerts(
    db: Annotated[Session, Depends(get_db)],
    stock_id: RowId | None = None,
    alert_type: AlertType | None = None,
    is_active: bool | None = None,
) -> list[Alert]:
    """List alerts, newest first. Filters can be combined."""
    return list_alerts(db, stock_id, alert_type, is_active)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AlertRead)
def create_price_alert(data: AlertCreate, db: Annotated[Session, Depends(get_db)]) -> Alert:
    """Add an alert for when a stock goes ABOVE or BELOW a price."""
    try:
        return create_alert(db, data)
    except StockNotFound as error:
        raise _stock_not_found(data.stock_id) from error


@router.post("/check", response_model=AlertCheckResult)
def check_price_alerts(db: Annotated[Session, Depends(get_db)]) -> dict:
    """Get the latest price for every active alert, and trigger those that reached their target."""
    try:
        return check_alerts(db)
    except BreezeSecretMissing as error:
        logger.error("Breeze quotes are not set up: %s", error)
        raise HTTPException(status_code=503, detail="Quotes are not set up. Add BREEZE_SECRET_KEY to the server settings") from error
    except BreezeSessionError as error:
        logger.error("Breeze session needed: %s", error)
        raise HTTPException(status_code=503, detail="Breeze session is missing or expired. Send a new one to POST /api/breeze/session") from error


@router.get("/{alert_id}", response_model=AlertRead)
def get_price_alert(alert_id: RowId, db: Annotated[Session, Depends(get_db)]) -> Alert:
    """Get one alert."""
    try:
        return get_alert(db, alert_id)
    except AlertNotFound as error:
        raise _alert_not_found(alert_id) from error


@router.patch("/{alert_id}", response_model=AlertRead)
def update_price_alert(alert_id: RowId, data: AlertUpdate, db: Annotated[Session, Depends(get_db)]) -> Alert:
    """Change an alert. Changing the stock, price or type of a triggered alert makes it active again."""
    try:
        return update_alert(db, alert_id, data)
    except AlertNotFound as error:
        raise _alert_not_found(alert_id) from error
    except StockNotFound as error:
        raise _stock_not_found(data.stock_id) from error


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_price_alert(alert_id: RowId, db: Annotated[Session, Depends(get_db)]) -> None:
    """Delete one alert."""
    try:
        delete_alert(db, alert_id)
    except AlertNotFound as error:
        raise _alert_not_found(alert_id) from error
