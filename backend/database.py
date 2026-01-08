"""
Database client and helpers for Supabase.
"""
from supabase import create_client, Client
from config import settings
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class Database:
    """Supabase database client wrapper."""

    def __init__(self):
        self.client: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_key
        )

    # User operations
    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        try:
            response = self.client.table("users").select("*").eq("id", user_id).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error getting user {user_id}: {e}")
            return None

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email."""
        try:
            response = self.client.table("users").select("*").eq("email", email).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error getting user by email {email}: {e}")
            return None

    async def create_or_update_user(self, user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create or update a user."""
        try:
            response = self.client.table("users").upsert(user_data).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error creating/updating user: {e}")
            return None

    async def update_user_tokens(
        self,
        user_id: str,
        access_token: str,
        refresh_token: str,
        expires_at: datetime
    ) -> bool:
        """Update user's Google OAuth tokens."""
        try:
            self.client.table("users").update({
                "google_access_token": access_token,
                "google_refresh_token": refresh_token,
                "token_expires_at": expires_at.isoformat(),
                "updated_at": datetime.utcnow().isoformat()
            }).eq("id", user_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating tokens for user {user_id}: {e}")
            return False

    async def get_users_with_expiring_tokens(self, hours: int = 1) -> List[Dict[str, Any]]:
        """Get users whose tokens expire within the specified hours."""
        try:
            expiry_threshold = (datetime.utcnow() + timedelta(hours=hours)).isoformat()
            response = self.client.table("users").select("*").lt(
                "token_expires_at", expiry_threshold
            ).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error getting users with expiring tokens: {e}")
            return []

    async def get_active_users(self) -> List[Dict[str, Any]]:
        """Get all active users with valid tokens."""
        try:
            response = self.client.table("users").select("*").not_.is_(
                "google_access_token", "null"
            ).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error getting active users: {e}")
            return []

    # Location operations
    async def get_locations_by_user(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all locations for a user."""
        try:
            response = self.client.table("locations").select("*").eq("user_id", user_id).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error getting locations for user {user_id}: {e}")
            return []

    async def get_location(self, location_id: str) -> Optional[Dict[str, Any]]:
        """Get a location by ID."""
        try:
            response = self.client.table("locations").select("*").eq("id", location_id).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error getting location {location_id}: {e}")
            return None

    async def create_or_update_location(self, location_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create or update a location."""
        try:
            response = self.client.table("locations").upsert(location_data).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error creating/updating location: {e}")
            return None

    async def update_location(self, location_id: str, updates: Dict[str, Any]) -> bool:
        """Update location settings."""
        try:
            self.client.table("locations").update(updates).eq("id", location_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating location {location_id}: {e}")
            return False

    # Review operations
    async def get_reviews(
        self,
        location_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get reviews with optional filters."""
        try:
            query = self.client.table("reviews").select("*")

            if location_id:
                query = query.eq("location_id", location_id)
            if status:
                query = query.eq("response_status", status)

            query = query.order("review_time", desc=True).limit(limit).offset(offset)
            response = query.execute()
            return response.data
        except Exception as e:
            logger.error(f"Error getting reviews: {e}")
            return []

    async def get_review(self, review_id: str) -> Optional[Dict[str, Any]]:
        """Get a review by ID."""
        try:
            response = self.client.table("reviews").select("*").eq("id", review_id).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error getting review {review_id}: {e}")
            return None

    async def get_review_by_google_id(self, google_review_id: str) -> Optional[Dict[str, Any]]:
        """Get a review by Google review ID."""
        try:
            response = self.client.table("reviews").select("*").eq(
                "google_review_id", google_review_id
            ).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error getting review by Google ID {google_review_id}: {e}")
            return None

    async def create_review(self, review_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create a new review."""
        try:
            response = self.client.table("reviews").insert(review_data).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"Error creating review: {e}")
            return None

    async def update_review(self, review_id: str, updates: Dict[str, Any]) -> bool:
        """Update a review."""
        try:
            updates["updated_at"] = datetime.utcnow().isoformat()
            self.client.table("reviews").update(updates).eq("id", review_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating review {review_id}: {e}")
            return False

    async def increment_reviews_this_month(self, user_id: str) -> bool:
        """Increment the reviews_this_month counter for a user."""
        try:
            user = await self.get_user(user_id)
            if user:
                new_count = (user.get("reviews_this_month", 0) or 0) + 1
                self.client.table("users").update({
                    "reviews_this_month": new_count,
                    "updated_at": datetime.utcnow().isoformat()
                }).eq("id", user_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error incrementing reviews for user {user_id}: {e}")
            return False


# Global database instance
db = Database()
