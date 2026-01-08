"""
Review Pulse - FastAPI Backend Application
AI-Powered Review Response SaaS
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import sys

from config import settings
from routers import auth, locations, reviews, webhooks
from jobs.scheduler import start_scheduler, stop_scheduler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup
    logger.info("Starting Review Pulse backend...")
    logger.info(f"App URL: {settings.app_url}")
    logger.info(f"API URL: {settings.api_url}")

    # Start background job scheduler
    start_scheduler()

    yield

    # Shutdown
    logger.info("Shutting down Review Pulse backend...")
    stop_scheduler()


# Create FastAPI app
app = FastAPI(
    title="Review Pulse API",
    description="AI-Powered Review Response SaaS Backend",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.app_url,
        "http://localhost:3000",
        "http://localhost:8000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler for unhandled exceptions.
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "message": str(exc) if settings.api_url.startswith("http://localhost") else "An error occurred"
        }
    )


# Include routers
app.include_router(auth.router)
app.include_router(locations.router)
app.include_router(reviews.router)
app.include_router(webhooks.router)


# Root endpoint
@app.get("/")
async def root():
    """
    Root endpoint - API health check.
    """
    return {
        "name": "Review Pulse API",
        "version": "1.0.0",
        "status": "operational",
        "description": "AI-Powered Review Response SaaS"
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint for monitoring.
    """
    return {
        "status": "healthy",
        "timestamp": "2026-01-08T00:00:00Z"
    }


# API info endpoint
@app.get("/api/info")
async def api_info():
    """
    API information and available endpoints.
    """
    return {
        "api_name": "Review Pulse API",
        "version": "1.0.0",
        "endpoints": {
            "authentication": [
                "GET /auth/google/login - Initiate Google OAuth",
                "GET /auth/google/callback - OAuth callback",
                "POST /auth/refresh - Refresh access token",
                "POST /auth/logout - Logout user",
                "GET /auth/me - Get current user"
            ],
            "locations": [
                "GET /locations - List user locations",
                "GET /locations/{id} - Get location by ID",
                "POST /locations/sync - Sync locations from Google",
                "PUT /locations/{id} - Update location settings"
            ],
            "reviews": [
                "GET /reviews - List reviews with filters",
                "GET /reviews/{id} - Get review by ID",
                "POST /reviews/sync - Sync reviews from Google",
                "POST /reviews/{id}/approve - Approve and post response",
                "POST /reviews/{id}/edit - Edit AI response",
                "POST /reviews/{id}/skip - Skip review",
                "POST /reviews/{id}/regenerate - Regenerate AI response"
            ],
            "webhooks": [
                "POST /webhooks/stripe - Stripe webhook handler",
                "POST /webhooks/stripe/create-checkout-session - Create Stripe checkout",
                "POST /webhooks/stripe/create-portal-session - Create customer portal"
            ]
        },
        "features": [
            "Google Business Profile integration",
            "AI-powered review responses using GPT-4o",
            "Automated review monitoring (every 15 minutes)",
            "Email notifications for new reviews",
            "Subscription billing with Stripe",
            "Multi-location support"
        ],
        "plans": {
            "free": {
                "price": "$0/month",
                "reviews": "5 reviews/month"
            },
            "starter": {
                "price": "$49/month",
                "reviews": "20 reviews/month"
            },
            "pro": {
                "price": "$99/month",
                "reviews": "Unlimited reviews"
            },
            "enterprise": {
                "price": "$149/month",
                "reviews": "Unlimited reviews + multi-location"
            }
        }
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
