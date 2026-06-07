from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router, seed_containers
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.models import CargoItem, Container, PackingPlan, PackingSettings, Placement, User  # noqa: F401


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix=settings.api_prefix)

    @app.on_event("startup")
    def startup():
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_containers(db)

    return app


app = create_app()
