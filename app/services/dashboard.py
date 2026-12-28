from app.data.sample_data import STOCKS
from app.schemas.dashboard import Stock


def list_stocks() -> list[Stock]:
    return [Stock(**stock) for stock in STOCKS]
