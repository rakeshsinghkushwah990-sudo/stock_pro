"""Client for ICICI Direct's Breeze API.

Docs: https://api.icicidirect.com/breezeapi/documents/index.html
"""

import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from typing import Literal

import httpx
from sqlalchemy.orm import Session

from app.core.config import INDIA_TIME, settings
from app.models.breeze_session import BreezeSession

CUSTOMER_URL = "https://api.icicidirect.com/breezeapi/api/v1/customerdetails"
HISTORY_URL = "https://breezeapi.icicidirect.com/api/v2/historicalcharts"
QUOTES_URL = "https://api.icicidirect.com/breezeapi/api/v1/quotes"
TIMEOUT_SECONDS = 20

Interval = Literal["1minute", "5minute", "30minute", "1day"]

# Breeze includes pre-open and after-market prices, and mixes them into its own 30-minute
# and daily candles. So 30-minute candles are built from 5-minute ones, after dropping
# prices outside market hours. Daily candles are used as Breeze sends them, because
# building years of them would take too many requests; their values can differ a little.
MARKET_OPEN = "09:15"
MARKET_CLOSE = "15:30"

# Breeze silently cuts results off at 1000 candles. These are the most candles
# it returns for one trading day, including those outside market hours.
MAX_CANDLES = 1000
CANDLES_PER_DAY = {"1minute": 385, "5minute": 78}

# Breeze adds a day to its daily candles only after that day, so the newest ones are
# built from 5-minute candles. This many calendar days fit in one request.
RECENT_DAYS = MAX_CANDLES // CANDLES_PER_DAY["5minute"]

# Longest period per interval, so one call stays well under Breeze's 100 requests a minute.
MAX_PERIOD_DAYS: dict[Interval, int] = {
    "1minute": 20,
    "5minute": 100,
    "30minute": 250,
    "1day": 1250,  # about 5 years
}
PARALLEL_REQUESTS = 4


class BreezeError(Exception):
    """Breeze could not be reached or rejected the request."""


class BreezeSessionError(BreezeError):
    """The API key or session is missing, wrong or expired."""


class BreezeSecretMissing(BreezeError):
    """The secret key, needed to sign some requests, is not set."""


class QuoteNotFound(LookupError):
    pass


class PeriodTooLong(ValueError):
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
        raise BreezeSessionError(message or "Breeze rejected the session")
    if "no data" in message.lower():
        return {"Success": []}
    if message and url == CUSTOMER_URL:
        # For example "Public Key does not exist." when the API key is wrong.
        raise BreezeSessionError(message)
    if message or response.status_code != 200 or "Success" not in body:
        raise BreezeError(message or f"Breeze returned HTTP {response.status_code}")
    return body


def _get_api_key() -> str:
    api_key = settings.breeze_api_key.get_secret_value()
    if not api_key:
        raise BreezeSessionError("BREEZE_API_KEY is not set")
    return api_key


def save_session(db: Session, session_id: str) -> None:
    """Exchange the session ID for the token Breeze expects on every request, and store it."""
    body = _call(CUSTOMER_URL, json={"SessionToken": session_id, "AppKey": _get_api_key()})
    token = (body["Success"] or {}).get("session_token")
    if not token:
        raise BreezeSessionError("Breeze did not return a session token")
    db.merge(BreezeSession(id=1, session_token=token, logged_in_at=datetime.now(timezone.utc)))
    db.commit()


def _get_session_token(db: Session) -> str:
    saved = db.get(BreezeSession, 1)
    if saved is None:
        raise BreezeSessionError("No Breeze session has been saved yet")
    return saved.session_token


def _to_candle(row: dict) -> dict:
    """Keep the useful fields; Breeze sends numbers as text."""
    volume = row.get("volume")
    return {
        "datetime": datetime.fromisoformat(row["datetime"]).isoformat(),
        **{field: float(row[field]) for field in ("open", "high", "low", "close")},
        "volume": None if volume is None else int(volume),
    }


def _fetch_candles(
    api_key: str, token: str, stock_code: str, interval: Interval, from_date: date, to_date: date
) -> list[dict]:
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


def _is_market_hours(candle: dict) -> bool:
    # The time is when the candle starts, so the last 5-minute candle is 15:25.
    return MARKET_OPEN <= candle["datetime"][11:16] < MARKET_CLOSE


def _candle_start(candle: dict, interval: Interval) -> str:
    """Return the start time of the longer candle that this candle belongs to."""
    if interval == "1day":
        return f"{candle['datetime'][:10]}T00:00:00"
    if interval == "30minute":
        start = datetime.fromisoformat(candle["datetime"])
        # Market candles start at 09:15, 09:45, 10:15 and so on.
        return (start - timedelta(minutes=(start.minute - 15) % 30)).isoformat()
    return candle["datetime"]


def _combine(start: str, candles: list[dict]) -> dict:
    return {
        "datetime": start,
        "open": candles[0]["open"],
        "high": max(c["high"] for c in candles),
        "low": min(c["low"] for c in candles),
        "close": candles[-1]["close"],
        "volume": sum(c["volume"] or 0 for c in candles),
    }


def _get_daily_history(api_key: str, token: str, stock_code: str, days: int) -> list[dict]:
    """Return Breeze's daily candles, plus the newest days that it hasn't added yet."""
    today = datetime.now(INDIA_TIME).date()
    # Enough calendar days to cover weekends and holidays.
    earliest = today - timedelta(days=days * 3 // 2 + 15)
    with ThreadPoolExecutor(PARALLEL_REQUESTS) as pool:
        recent = pool.submit(
            _fetch_candles, api_key, token, stock_code, "5minute", today - timedelta(days=RECENT_DAYS - 1), today
        )
        requests = []
        range_end = today
        while range_end >= earliest:
            range_start = max(range_end - timedelta(days=MAX_CANDLES - 1), earliest)
            requests.append(pool.submit(_fetch_candles, api_key, token, stock_code, "1day", range_start, range_end))
            range_end = range_start - timedelta(days=1)

        by_day = {_candle_start(candle, "1day"): candle for request in requests for candle in request.result()}
        latest = max(by_day, default="")
        newer: dict[str, list[dict]] = {}
        for candle in sorted(recent.result(), key=lambda candle: candle["datetime"]):
            day = _candle_start(candle, "1day")
            if day > latest and _is_market_hours(candle):
                newer.setdefault(day, []).append(candle)

    by_day.update({day: _combine(day, candles) for day, candles in newer.items()})
    return [{**by_day[day], "datetime": day} for day in sorted(by_day)[-days:]]


def get_price_history(db: Session, stock_code: str, interval: Interval, days: int) -> list[dict]:
    """Return candles for the last `days` trading days, oldest first.

    All except daily candles cover only 9:15 AM to 3:30 PM.
    """
    if days > MAX_PERIOD_DAYS[interval]:
        raise PeriodTooLong(f"Too long for {interval}: use at most {MAX_PERIOD_DAYS[interval]}days")
    api_key = _get_api_key()
    token = _get_session_token(db)
    if interval == "1day":
        return _get_daily_history(api_key, token, stock_code, days)
    source: Interval = "1minute" if interval == "1minute" else "5minute"

    # Work backwards from today, in date ranges small enough for one Breeze request,
    # until there are enough trading days. Weekends and holidays return nothing.
    range_days = MAX_CANDLES // CANDLES_PER_DAY[source]
    range_end = datetime.now(INDIA_TIME).date()
    # Stop here for stocks that have not been listed for the whole period.
    earliest = range_end - timedelta(days=days * 3 // 2 + 15)
    by_day: dict[str, list[dict]] = {}
    with ThreadPoolExecutor(PARALLEL_REQUESTS) as pool:
        while len(by_day) < days and range_end >= earliest:
            calendar_days = math.ceil((days - len(by_day)) * 7 / 5)
            requests = []
            for _ in range(math.ceil(calendar_days / range_days)):
                range_start = max(range_end - timedelta(days=range_days - 1), earliest)
                requests.append(
                    pool.submit(_fetch_candles, api_key, token, stock_code, source, range_start, range_end)
                )
                range_end = range_start - timedelta(days=1)
                if range_end < earliest:
                    break
            for request in requests:
                for candle in request.result():
                    if _is_market_hours(candle):
                        by_day.setdefault(candle["datetime"][:10], []).append(candle)

    candles = [candle for day in sorted(by_day)[-days:] for candle in by_day[day]]
    candles.sort(key=lambda candle: candle["datetime"])
    groups: dict[str, list[dict]] = {}
    for candle in candles:
        groups.setdefault(_candle_start(candle, interval), []).append(candle)
    return [_combine(start, group) for start, group in groups.items()]


def _signed_call(url: str, api_key: str, token: str, params: dict[str, str]) -> dict:
    """Call an endpoint that needs a checksum of the time, the request body and the secret key."""
    secret_key = settings.breeze_secret_key.get_secret_value()
    if not secret_key:
        raise BreezeSecretMissing("BREEZE_SECRET_KEY is not set")
    # The body sent must be exactly the text that was signed.
    payload = json.dumps(params, separators=(",", ":"))
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    checksum = hashlib.sha256((timestamp + payload + secret_key).encode()).hexdigest()
    return _call(
        url,
        content=payload,
        headers={
            "Content-Type": "application/json",
            "X-Checksum": f"token {checksum}",
            "X-Timestamp": timestamp,
            "X-AppKey": api_key,
            "X-SessionToken": token,
        },
    )


def _to_quote(row: dict) -> dict:
    """Keep the useful fields under clearer names; Breeze sends some numbers as text."""
    traded_at = row.get("ltt")
    return {
        "stock_code": row["stock_code"],
        "exchange": row["exchange_code"],
        "last_price": float(row["ltp"]),
        "last_traded_at": datetime.strptime(traded_at, "%d-%b-%Y %H:%M:%S").isoformat() if traded_at else None,
        "change_percent": float(row["ltp_percent_change"]),
        **{field: float(row[field]) for field in ("open", "high", "low", "previous_close")},
        "volume": int(row["total_quantity_traded"]),
        "best_bid_price": float(row["best_bid_price"]),
        "best_bid_quantity": int(row["best_bid_quantity"]),
        "best_offer_price": float(row["best_offer_price"]),
        "best_offer_quantity": int(row["best_offer_quantity"]),
        "upper_circuit": float(row["upper_circuit"]),
        "lower_circuit": float(row["lower_circuit"]),
    }


def get_quote(db: Session, stock_code: str) -> dict:
    """Return the latest NSE price of one stock."""
    body = _signed_call(
        QUOTES_URL,
        _get_api_key(),
        _get_session_token(db),
        {
            "stock_code": stock_code,
            "exchange_code": "NSE",
            # Only futures and options use these three, but Breeze expects them to be present.
            "expiry_date": "",
            "product_type": "cash",
            "right": "",
            "strike_price": "",
        },
    )
    try:
        # Ignore rows for any other exchange.
        for row in body["Success"] or []:
            if row["exchange_code"] == "NSE":
                return _to_quote(row)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise BreezeError("Breeze returned data in an unexpected format") from error
    raise QuoteNotFound(f"No NSE quote found for stock code {stock_code}")
