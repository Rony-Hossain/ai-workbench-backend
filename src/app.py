# workbench/backend/src/app.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.http import router as http_router
from core.state import init_state


def create_app() -> FastAPI:
    init_state()  # load workspace registry on startup

    app = FastAPI(title="AI Workspace Workbench Backend", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # tighten later
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(http_router, prefix="/api")

    return app


app = create_app()
