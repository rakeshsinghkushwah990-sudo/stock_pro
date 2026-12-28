"""Finds Breeze's own stock code for an NSE symbol, e.g. RELIANCE -> RELIND.

ICICI publishes the list as a zip file, updated every morning. No login is needed.
"""

import csv
import io
import logging
import time
import zipfile
from threading import Lock

import httpx

from app.services.breeze import BreezeError

logger = logging.getLogger("uvicorn.error")

SECURITY_MASTER_URL = "https://directlink.icicidirect.com/NewSecurityMaster/SecurityMaster.zip"
NSE_FILE = "NSEScripMaster.txt"
REFRESH_SECONDS = 12 * 60 * 60
RETRY_SECONDS = 5 * 60

# Some symbols also have bonds or warrants listed; these series are the shares.
SHARE_SERIES = {"EQ", "BE", "BZ", "SM", "ST"}


class SymbolNotFound(LookupError):
    pass


_codes: dict[str, dict[str, str]] = {}
_refresh_at = float("-inf")
_lock = Lock()


def _download() -> dict[str, dict[str, str]]:
    try:
        response = httpx.get(SECURITY_MASTER_URL, timeout=40)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive, archive.open(NSE_FILE) as file:
            text = io.TextIOWrapper(file, encoding="utf-8", errors="replace")
            codes: dict[str, dict[str, str]] = {}
            for row in csv.DictReader(text, skipinitialspace=True):
                symbol = row["ExchangeCode"].strip().upper()
                if symbol and (symbol not in codes or row["Series"] in SHARE_SERIES):
                    codes[symbol] = {
                        "symbol": symbol,
                        "stock_code": row["ShortName"].strip(),
                        "token": row["Token"].strip(),
                        "company_name": row["CompanyName"].strip(),
                    }
    except (httpx.HTTPError, zipfile.BadZipFile, KeyError, AttributeError) as error:
        raise BreezeError("Could not read ICICI's stock code list") from error
    if not codes:
        raise BreezeError("ICICI's stock code list is empty")
    return codes


def find_stock_code(symbol: str) -> dict[str, str]:
    """Return the symbol, its Breeze stock code, its NSE token and the company name."""
    global _codes, _refresh_at
    symbol = symbol.strip().upper()
    with _lock:
        if time.monotonic() >= _refresh_at:
            try:
                _codes = _download()
                _refresh_at = time.monotonic() + REFRESH_SECONDS
            except BreezeError as error:
                if not _codes:
                    raise
                # Codes rarely change, so keep using the old list and retry soon.
                logger.warning("%s; using the previous list", error)
                _refresh_at = time.monotonic() + RETRY_SECONDS
        codes = _codes
    if symbol not in codes:
        raise SymbolNotFound(f"No NSE stock found for symbol {symbol}")
    return codes[symbol]
