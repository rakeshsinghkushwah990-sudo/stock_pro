from fastapi import APIRouter

from app.api.routes import breeze, dashboard, health, history, stock, stock_code, watchlist

# Register each new route file here.
api_router = APIRouter()
api_router.include_router(dashboard.router)
api_router.include_router(health.router)
api_router.include_router(history.router)
api_router.include_router(breeze.router)
api_router.include_router(stock.router)
api_router.include_router(stock_code.router)
api_router.include_router(watchlist.router)
