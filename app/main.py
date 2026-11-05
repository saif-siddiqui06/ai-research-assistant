"""FastAPI application entrypoint for the AI Research Assistant."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as research_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.database.database import init_db

# Initialize application logging
setup_logging()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application startup and shutdown lifecycle management."""
    settings = get_settings()
    logger.info("Initializing application (Environment: %s)...", settings.app_env)

    # Initialize SQLite database schema
    await init_db()

    logger.info(
        "AI Research Assistant ready (Demo mode: %s, Model: %s)",
        settings.is_demo_mode,
        settings.openai_model,
    )
    yield
    logger.info("Application shutting down.")


app = FastAPI(
    title="AI Research Assistant API",
    description=(
        "Production-oriented automated research assistant powered by "
        "LangChain, LangGraph, Tavily Search, and FastAPI."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"], summary="Health check")
async def health_check() -> dict[str, str]:
    """Verify backend API service health."""
    settings = get_settings()
    return {
        "status": "healthy",
        "demo_mode": str(settings.is_demo_mode),
        "environment": settings.app_env,
    }


# Mount research routes
app.include_router(research_router)


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )
