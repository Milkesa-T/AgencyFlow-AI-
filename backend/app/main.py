from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.approvals import router as approvals_router
from app.api.v1.communications import router as communications_router
from app.api.v1.follow_ups import router as follow_ups_router
from app.api.v1.leads import router as leads_router
from app.api.v1.templates import router as templates_router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.models import approval as _approval_models  # noqa: F401 — ensure ORM models are registered
from app.models import communication as _comm_models  # noqa: F401 — ensure ORM models are registered
from app.models import follow_up as _follow_up_models  # noqa: F401 — ensure ORM models are registered
from app.models import lead as _lead_models  # noqa: F401 — ensure ORM models are registered
from app.models import template as _template_models  # noqa: F401 — ensure ORM models are registered


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure tables exist in local dev if migrations haven't been run yet
    Base.metadata.create_all(bind=engine)
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="AgencyFlow AI — Intelligent Lead Acquisition & Qualification API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(leads_router)
app.include_router(communications_router)
app.include_router(templates_router)
app.include_router(approvals_router)
app.include_router(follow_ups_router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "agencyflow-backend", "env": settings.app_env}
