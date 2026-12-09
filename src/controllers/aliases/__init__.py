"""Alias endpoints, one module per entity type, mounted like the resource routers in `src/api_v1.py`.

Only parent segments redirect (308) on an Alias: the last segment takes any Ref.
"""

from fastapi import APIRouter

from src.controllers.aliases.bundles import router as bundles_router
from src.controllers.aliases.categories import router as categories_router
from src.controllers.aliases.locations import router as locations_router
from src.controllers.aliases.products import router as products_router
from src.controllers.aliases.stores import router as stores_router
from src.controllers.aliases.variants import router as variants_router

router = APIRouter()

router.include_router(stores_router, prefix="/stores")
router.include_router(categories_router, prefix="/categories")
router.include_router(locations_router, prefix="/locations")
router.include_router(products_router, prefix="/products")
router.include_router(variants_router, prefix="/variants")
router.include_router(bundles_router, prefix="/bundles")
