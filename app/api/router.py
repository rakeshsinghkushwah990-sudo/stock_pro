from fastapi import APIRouter

from app.api.routes import dashboard, health, stock

# Register each new route file here.
api_router = APIRouter()
api_router.include_router(dashboard.router)
api_router.include_router(health.router)
api_router.include_router(stock.router)
