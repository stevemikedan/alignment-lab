from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alignment_lab.config import get_settings
from alignment_lab.db.session import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.is_sqlite:
        await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    from alignment_lab.models.router import router as models_router
    from alignment_lab.scenarios.router import router as scenarios_router
    from alignment_lab.evaluations.router import router as evals_router
    from alignment_lab.sandbox.router import router as sandbox_router
    from alignment_lab.plugins.router import router as plugins_router

    app.include_router(models_router, prefix="/api/models", tags=["models"])
    app.include_router(scenarios_router, prefix="/api/scenarios", tags=["scenarios"])
    app.include_router(evals_router, prefix="/api/evals", tags=["evaluations"])
    app.include_router(sandbox_router, prefix="/api/sandbox", tags=["sandbox"])
    app.include_router(plugins_router, prefix="/api/plugins", tags=["plugins"])

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
