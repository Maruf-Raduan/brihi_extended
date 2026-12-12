from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agri import __version__
from agri.api import live
from agri.api.routers import router
from agri.config import get_settings
from agri.db.pool import close_pool, open_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    yield
    close_pool()


def create_app() -> FastAPI:
    app = FastAPI(title="Agri rice advisory API", version=__version__, lifespan=lifespan)
    origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    app.include_router(live.router)

    @app.get("/health", tags=["system"])
    def health():
        from agri.db.pool import open_pool as op
        with op().connection() as c:
            c.execute("select 1")
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
