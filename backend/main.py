
from fastapi import FastAPI

from routes.donations import (
    router as donations_router,
    pickups_router,
    stats_router
)


app = FastAPI(
    title="FeastForward API",
    description="Food redistribution platform connecting food donors with NGOs.",
    version="1.0.0"
)


# Register API routers
app.include_router(donations_router)
app.include_router(pickups_router)
app.include_router(stats_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to FeastForward API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "FeastForward Backend"
    }
