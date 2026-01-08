"""
Authentication router for Google OAuth.
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Optional
import httpx
import logging

from config import settings
from database import db
from services.google import oauth, refresh_access_token
from services.email import send_welcome_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class RefreshTokenRequest(BaseModel):
    user_id: str


@router.get("/google/login")
async def google_login(request: Request):
    """
    Initiate Google OAuth flow.
    """
    redirect_uri = settings.google_redirect_uri
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback")
async def google_callback(request: Request):
    """
    Handle Google OAuth callback.
    Exchange authorization code for access token and create/update user.
    """
    try:
        # Get the authorization token
        token = await oauth.google.authorize_access_token(request)

        # Get user info
        user_info = token.get('userinfo')
        if not user_info:
            # Fetch user info if not included
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    'https://www.googleapis.com/oauth2/v2/userinfo',
                    headers={'Authorization': f'Bearer {token["access_token"]}'}
                )
                user_info = resp.json()

        email = user_info.get('email')
        user_id = user_info.get('sub')  # Google's user ID

        if not email or not user_id:
            raise HTTPException(status_code=400, detail="Failed to get user information from Google")

        logger.info(f"User authenticated: {email}")

        # Calculate token expiry
        expires_in = token.get('expires_in', 3600)
        expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

        # Check if user exists
        existing_user = await db.get_user_by_email(email)
        is_new_user = existing_user is None

        # Create or update user in database
        user_data = {
            "id": user_id,
            "email": email,
            "google_access_token": token['access_token'],
            "google_refresh_token": token.get('refresh_token'),
            "token_expires_at": expires_at.isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }

        if is_new_user:
            user_data["created_at"] = datetime.utcnow().isoformat()
            user_data["plan"] = "free"
            user_data["reviews_this_month"] = 0

        user = await db.create_or_update_user(user_data)

        if not user:
            raise HTTPException(status_code=500, detail="Failed to create user")

        # Send welcome email for new users
        if is_new_user:
            await send_welcome_email(email, user_info.get('name'))

        # In production, you would generate a JWT here
        # For now, redirect to dashboard with user_id
        dashboard_url = f"{settings.app_url}/dashboard?user_id={user_id}"
        return RedirectResponse(url=dashboard_url)

    except Exception as e:
        logger.error(f"Error in Google OAuth callback: {e}")
        error_url = f"{settings.app_url}/login?error=authentication_failed"
        return RedirectResponse(url=error_url)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: RefreshTokenRequest):
    """
    Refresh user's Google access token.
    """
    try:
        user = await db.get_user(request.user_id)

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        refresh_token = user.get("google_refresh_token")
        if not refresh_token:
            raise HTTPException(status_code=400, detail="No refresh token available")

        # Refresh the token
        token_data = await refresh_access_token(refresh_token)

        if not token_data:
            raise HTTPException(status_code=500, detail="Failed to refresh token")

        # Update user tokens
        new_access_token = token_data["access_token"]
        expires_at = datetime.utcnow() + timedelta(seconds=token_data["expires_in"])

        await db.update_user_tokens(
            user_id=user["id"],
            access_token=new_access_token,
            refresh_token=refresh_token,
            expires_at=expires_at
        )

        return TokenResponse(
            access_token=new_access_token,
            user_id=user["id"],
            email=user["email"]
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error refreshing token: {e}")
        raise HTTPException(status_code=500, detail="Failed to refresh token")


@router.post("/logout")
async def logout(user_id: str):
    """
    Logout user (revoke tokens).
    """
    try:
        user = await db.get_user(user_id)

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Clear tokens
        await db.update_user_tokens(
            user_id=user_id,
            access_token=None,
            refresh_token=None,
            expires_at=None
        )

        return {"message": "Logged out successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error logging out: {e}")
        raise HTTPException(status_code=500, detail="Failed to logout")


@router.get("/me")
async def get_current_user(user_id: str):
    """
    Get current authenticated user.
    """
    try:
        user = await db.get_user(user_id)

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Don't expose sensitive tokens
        safe_user = {
            "id": user["id"],
            "email": user["email"],
            "plan": user.get("plan", "free"),
            "reviews_this_month": user.get("reviews_this_month", 0),
            "billing_cycle_start": user.get("billing_cycle_start"),
            "created_at": user.get("created_at")
        }

        return safe_user

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user: {e}")
        raise HTTPException(status_code=500, detail="Failed to get user")
