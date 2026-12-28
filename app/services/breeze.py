"""Client for ICICI Direct's Breeze API.

Docs: https://api.icicidirect.com/breezeapi/documents/index.html
"""

from datetime import date, datetime, timedelta, timezone
from typing import Literal
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.breeze_session import BreezeSession

LOGIN_PAGE_URL = "https://api.icicidirect.com/apiuser/login"
CUSTOMER_URL = "https://api.icicidirect.com/breezeapi/api/v1/customerdetails"
HISTORY_URL = "https://breezeapi.icicidirect.com/api/v2/historicalcharts"
TIMEOUT_SECONDS = 20

Interval = Literal["1minute", "5minute", "30minute", "1day"]

# Breeze returns at most 1000 candles per request. NSE trades 375 minutes a day.
MAX_CANDLES = 1000
CANDLES_PER_DAY: dict[Interval, int] = {
    "1minute": 375,
    "5minute": 75,
    "30minute": 13,
    "1day": 1,
}


class BreezeError(Exception):
    """Breeze could not be reached or rejected the request."""


class BreezeLoginRequired(BreezeError):
    """The API key or session is missing, wrong or expired."""


class DateRangeError(ValueError):
    pass


def _call(url: str, **kwargs) -> dict:
    try:
        response = httpx.request("GET", url, timeout=TIMEOUT_SECONDS, **kwargs)
    except httpx.HTTPError as error:
        raise BreezeError("Could not reach Breeze") from error
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        body = {}

    message = str(body.get("Error") or body.get("message") or "")
    if response.status_code in (401, 403) or "session" in message.lower():
        raise BreezeLoginRequired(message or "Breeze rejected the login")
    if "no data" in message.lower():
        return {"Success": []}
    if message and url == CUSTOMER_URL:
        # For example "Public Key does not exist." when the API key is wrong.
        raise BreezeLoginRequired(message)
    if message or response.status_code != 200 or "Success" not in body:
        raise BreezeError(message or f"Breeze returned HTTP {response.status_code}")
    return body


def _get_api_key() -> str:
    api_key = settings.breeze_api_key.get_secret_value()
    if not api_key:
        raise BreezeLoginRequired("BREEZE_API_KEY is not set")
    return api_key


def build_login_url() -> str:
    return f"{LOGIN_PAGE_URL}?api_key={quote(_get_api_key(), safe='')}"


def save_login(db: Session, api_session: str) -> None:
    """Exchange the API_Session from the login page for a session token and store it."""
    body = _call(CUSTOMER_URL, json={"SessionToken": api_session, "AppKey": _get_api_key()})
    token = (body["Success"] or {}).get("session_token")
    if not token:
        raise BreezeLoginRequired("Breeze did not return a session token")
    db.merge(BreezeSession(id=1, session_token=token, logged_in_at=datetime.now(timezone.utc)))
    db.commit()


def _get_session_token(db: Session) -> str:
    login = db.get(BreezeSession, 1)
    if login is None:
        raise BreezeLoginRequired("Nobody has logged in to Breeze yet")
    return login.session_token


def _check_range(interval: Interval, from_date: date, to_date: date) -> None:
    if from_date > to_date:
        raise DateRangeError("from_date must not be after to_date")
    max_days = MAX_CANDLES // CANDLES_PER_DAY[interval]
    total_days = (to_date - from_date).days + 1
    # Markets are closed at weekends, so only weekdays count towards the limit.
    full_weeks, extra_days = divmod(total_days, 7)
    weekdays = full_weeks * 5 + sum(
        (from_date + timedelta(days=i)).weekday() < 5 for i in range(extra_days)
    )
    if weekdays > max_days:
        raise DateRangeError(f"Too long for {interval}: use at most {max_days} weekdays per request")


def _to_candle(row: dict) -> dict:
    """Keep the useful fields; Breeze sends numbers as text."""
    volume = row.get("volume")
    return {
        "datetime": datetime.fromisoformat(row["datetime"]).isoformat(),
        **{field: float(row[field]) for field in ("open", "high", "low", "close")},
        "volume": None if volume is None else int(volume),
    }


def get_price_history(
    db: Session, stock_code: str, interval: Interval, from_date: date, to_date: date
) -> list[dict]:
    _check_range(interval, from_date, to_date)
    api_key = _get_api_key()
    token = _get_session_token(db)
    body = _call(
        HISTORY_URL,
        params={
            "stock_code": stock_code,
            "exch_code": "NSE",
            "product_type": "cash",
            "interval": interval,
            "from_date": f"{from_date}T00:00:00.000Z",
            "to_date": f"{to_date}T23:59:59.000Z",
        },
        headers={
            "Content-Type": "application/json",
            "apikey": api_key,
            "X-SessionToken": token,
        },
    )
    try:
        return [_to_candle(row) for row in body["Success"] or []]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise BreezeError("Breeze returned data in an unexpected format") from error
