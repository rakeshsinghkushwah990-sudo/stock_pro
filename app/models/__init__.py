# Import every table here so Alembic can find it.
from app.models.alert import Alert
from app.models.breeze_session import BreezeSession
from app.models.stock import Stock
from app.models.watchlist import WatchlistItem

__all__ = ["Alert", "BreezeSession", "Stock", "WatchlistItem"]
