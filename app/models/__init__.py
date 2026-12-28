# Import every table here so Alembic can find it.
from app.models.stock import Stock

__all__ = ["Stock"]
