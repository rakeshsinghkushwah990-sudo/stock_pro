from fastapi import APIRouter

from app.schemas.dashboard import Stock
from app.services.dashboard import list_stocks

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard() -> list[Stock]:
    """List the stocks shown on the home page."""
    return list_stocks()
