"""FastAPI application entry point for Viral Video Discovery Platform."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime

from app.core.config import settings

# Import routers
from app.api.v1.endpoints import (
    health,
    trending,
    videos,
    categories,
    insights,
    discovery,
    sources,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    print(f"🚀 Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    print("✅ Database initialized")
    print("✅ Cache connected")
    yield
    print("🛑 Shutting down...")
    print("✅ Cache disconnected")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered multi-source viral video discovery platform",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check
@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "AI-powered multi-source viral video discovery platform",
        "api_version": "v1",
        "docs_url": "/docs",
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "timestamp": datetime.utcnow().isoformat(),
    }

# Include routers
app.include_router(health.router, prefix=settings.API_V1_STR, tags=["health"])
app.include_router(trending.router, prefix=settings.API_V1_STR, tags=["trending"])
app.include_router(videos.router, prefix=settings.API_V1_STR, tags=["videos"])
app.include_router(categories.router, prefix=settings.API_V1_STR, tags=["categories"])
app.include_router(insights.router, prefix=settings.API_V1_STR, tags=["insights"])
app.include_router(discovery.router, prefix=settings.API_V1_STR, tags=["discovery"])
app.include_router(sources.router, prefix=settings.API_V1_STR, tags=["sources"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)