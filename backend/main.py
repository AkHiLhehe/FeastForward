import os

from fastapi import FastAPI
from auth import CognitoIdentityMiddleware
from fastapi.middleware.cors import CORSMiddleware

from routes.donations import (
    router as donations_router,
    pickups_router,
    stats_router,
)
from routes.users import router as organisations_router, profile_router
from routes.analytics import router as analytics_router
from routes.winter import router as winter_router
from routes.rescue import router as rescue_router
from routes.notifications import router as notifications_router
from routes.ai_draft import router as ai_draft_router
from routes.contacts import router as contacts_router

app = FastAPI(
    title="FeastForward API",
    description="Food redistribution platform connecting donors and NGOs.",
    version="1.1.0",
)

# Explicit origins for local React/Vite development.
origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(CognitoIdentityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Organisation-ID", "Authorization"],
)

app.include_router(donations_router)
app.include_router(pickups_router)
app.include_router(stats_router)
app.include_router(organisations_router)
app.include_router(profile_router)
app.include_router(analytics_router)
app.include_router(winter_router)
app.include_router(rescue_router)
app.include_router(notifications_router)
app.include_router(ai_draft_router)
app.include_router(contacts_router)


@app.get("/")
def home():
    return {"message": "Welcome to FeastForward API", "status": "running"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "FeastForward Backend"}
