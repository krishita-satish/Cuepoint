"""Cuepoint FastAPI application entrypoint (Phase 1 + Phase 2 + Phase 3)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers.intelligence import router as intelligence_router
from app.routers.phase3 import router as phase3_router
from app.routers.signals import router as signals_router
from app.routers.validation import router as validation_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Cuepoint — Evidence-first Consumer & Product Opportunity Intelligence Engine.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Phase 4 & Phase 3 before Phase 1 so static paths resolve cleanly
app.include_router(validation_router)
app.include_router(phase3_router)
app.include_router(signals_router)
app.include_router(intelligence_router)


@app.get("/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "product": "Cuepoint",
        "version": settings.app_version,
        "data_mode": settings.data_mode,
        "db_backend": settings.active_db_backend,
        "supabase_configured": settings.is_supabase_configured,
    }
