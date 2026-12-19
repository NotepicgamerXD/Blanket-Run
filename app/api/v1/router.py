from fastapi import APIRouter

from app.auth.router import router as auth_router
from app.donations.router import router as donations_router
from app.inventory.router import router as inventory_router
from app.requests.router import router as requests_router
from app.storage.router import router as storage_router


api_router = APIRouter()

api_router.include_router(auth_router, prefix='/auth', tags=['auth'])
api_router.include_router(donations_router, prefix='/donations', tags=['donations'])
api_router.include_router(inventory_router, prefix='/inventory', tags=['inventory'])
api_router.include_router(requests_router, prefix='/requests', tags=['requests'])
api_router.include_router(storage_router, prefix='/files', tags=['files'])