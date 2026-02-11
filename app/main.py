from fastapi import FastAPI
from app.config.settings import get_settings
from app.api.routes import router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Compliance Document Upload Microservice",
)

# Register API routes
app.include_router(router, prefix=settings.api_v1_prefix)

@app.get("/health")
async def health():
    """
    Lightweight health endpoint
    Used by monitoring / Kubernetes / other services
    """
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "status": "healthy"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )