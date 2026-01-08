"""
Google Business Profile API client for fetching locations and reviews.
"""
import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from authlib.integrations.starlette_client import OAuth
from config import settings
import logging

logger = logging.getLogger(__name__)

# OAuth client
oauth = OAuth()
oauth.register(
    name='google',
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': ' '.join(settings.google_scopes)
    }
)


async def fetch_locations(access_token: str) -> List[Dict[str, Any]]:
    """
    Fetch all business locations for the authenticated user.

    Args:
        access_token: Google OAuth access token

    Returns:
        List of location dictionaries
    """
    try:
        async with httpx.AsyncClient() as client:
            # First, get accounts
            logger.info("Fetching Google Business accounts")
            accounts_resp = await client.get(
                "https://mybusinessaccountmanagement.googleapis.com/v1/accounts",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=30.0
            )

            if accounts_resp.status_code != 200:
                logger.error(f"Failed to fetch accounts: {accounts_resp.text}")
                return []

            accounts = accounts_resp.json().get("accounts", [])
            logger.info(f"Found {len(accounts)} Google Business accounts")

            all_locations = []
            for account in accounts:
                account_name = account["name"]
                logger.info(f"Fetching locations for account: {account_name}")

                # Fetch locations for this account
                locations_resp = await client.get(
                    f"https://mybusinessbusinessinformation.googleapis.com/v1/{account_name}/locations",
                    headers={"Authorization": f"Bearer {access_token}"},
                    timeout=30.0
                )

                if locations_resp.status_code == 200:
                    locations = locations_resp.json().get("locations", [])
                    all_locations.extend(locations)
                    logger.info(f"Found {len(locations)} locations for account {account_name}")
                else:
                    logger.error(f"Failed to fetch locations for {account_name}: {locations_resp.text}")

            logger.info(f"Total locations fetched: {len(all_locations)}")
            return all_locations

    except httpx.TimeoutException:
        logger.error("Timeout while fetching locations")
        return []
    except Exception as e:
        logger.error(f"Error fetching locations: {e}")
        return []


async def fetch_reviews(access_token: str, location_name: str) -> List[Dict[str, Any]]:
    """
    Fetch reviews for a specific location.

    Args:
        access_token: Google OAuth access token
        location_name: Google location resource name (e.g., "accounts/123/locations/456")

    Returns:
        List of review dictionaries
    """
    try:
        async with httpx.AsyncClient() as client:
            logger.info(f"Fetching reviews for location: {location_name}")

            response = await client.get(
                f"https://mybusiness.googleapis.com/v4/{location_name}/reviews",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=30.0
            )

            if response.status_code != 200:
                logger.error(f"Failed to fetch reviews: {response.text}")
                return []

            reviews = response.json().get("reviews", [])
            logger.info(f"Found {len(reviews)} reviews for {location_name}")
            return reviews

    except httpx.TimeoutException:
        logger.error("Timeout while fetching reviews")
        return []
    except Exception as e:
        logger.error(f"Error fetching reviews: {e}")
        return []


async def post_review_response(
    access_token: str,
    review_name: str,
    response_text: str
) -> Optional[Dict[str, Any]]:
    """
    Post a response to a review.

    Args:
        access_token: Google OAuth access token
        review_name: Google review resource name
        response_text: The response text to post

    Returns:
        Response data or None if failed
    """
    try:
        async with httpx.AsyncClient() as client:
            logger.info(f"Posting response to review: {review_name}")

            response = await client.put(
                f"https://mybusiness.googleapis.com/v4/{review_name}/reply",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                },
                json={"comment": response_text},
                timeout=30.0
            )

            if response.status_code in [200, 201]:
                logger.info(f"Successfully posted response to {review_name}")
                return response.json()
            else:
                logger.error(f"Failed to post response: {response.text}")
                return None

    except httpx.TimeoutException:
        logger.error("Timeout while posting review response")
        return None
    except Exception as e:
        logger.error(f"Error posting review response: {e}")
        return None


async def refresh_access_token(refresh_token: str) -> Optional[Dict[str, Any]]:
    """
    Refresh Google OAuth access token.

    Args:
        refresh_token: Google OAuth refresh token

    Returns:
        Dictionary with new access_token, expires_in, etc. or None if failed
    """
    try:
        async with httpx.AsyncClient() as client:
            logger.info("Refreshing Google OAuth access token")

            response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token"
                },
                timeout=30.0
            )

            if response.status_code == 200:
                token_data = response.json()
                logger.info("Successfully refreshed access token")
                return token_data
            else:
                logger.error(f"Failed to refresh token: {response.text}")
                return None

    except httpx.TimeoutException:
        logger.error("Timeout while refreshing token")
        return None
    except Exception as e:
        logger.error(f"Error refreshing token: {e}")
        return None


async def get_valid_access_token(user: Dict[str, Any]) -> Optional[str]:
    """
    Get a valid access token for a user, refreshing if needed.

    Args:
        user: User dictionary with token data

    Returns:
        Valid access token or None if unable to get one
    """
    from database import db

    access_token = user.get("google_access_token")
    refresh_token = user.get("google_refresh_token")
    expires_at = user.get("token_expires_at")

    # Check if token is expired or will expire soon (within 5 minutes)
    if expires_at:
        expiry = datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
        if expiry < datetime.utcnow() + timedelta(minutes=5):
            logger.info(f"Token expired or expiring soon for user {user['id']}, refreshing...")

            if refresh_token:
                token_data = await refresh_access_token(refresh_token)
                if token_data:
                    new_access_token = token_data["access_token"]
                    new_expires_at = datetime.utcnow() + timedelta(seconds=token_data["expires_in"])

                    # Update user tokens in database
                    await db.update_user_tokens(
                        user_id=user["id"],
                        access_token=new_access_token,
                        refresh_token=refresh_token,
                        expires_at=new_expires_at
                    )

                    return new_access_token
                else:
                    logger.error(f"Failed to refresh token for user {user['id']}")
                    return None
            else:
                logger.error(f"No refresh token available for user {user['id']}")
                return None

    return access_token


def parse_google_location(location_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parse Google location data into our database format.

    Args:
        location_data: Raw location data from Google API

    Returns:
        Parsed location dictionary
    """
    return {
        "google_location_id": location_data.get("name", ""),
        "name": location_data.get("title", location_data.get("locationName", "Unknown")),
        "address": location_data.get("storefrontAddress", {}).get("addressLines", [""])[0]
        if "storefrontAddress" in location_data else None,
        "phone": location_data.get("phoneNumbers", {}).get("primaryPhone"),
        "category": location_data.get("categories", {}).get("primaryCategory", {}).get("displayName")
    }


def parse_google_review(review_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parse Google review data into our database format.

    Args:
        review_data: Raw review data from Google API

    Returns:
        Parsed review dictionary
    """
    return {
        "google_review_id": review_data.get("reviewId", review_data.get("name", "")),
        "reviewer_name": review_data.get("reviewer", {}).get("displayName"),
        "star_rating": review_data.get("starRating", "STAR_RATING_UNSPECIFIED"),
        "review_text": review_data.get("comment", ""),
        "review_time": review_data.get("createTime")
    }


def convert_star_rating(rating_string: str) -> int:
    """
    Convert Google's star rating string to integer.

    Args:
        rating_string: Rating string like "FIVE", "FOUR", etc.

    Returns:
        Integer rating (1-5)
    """
    rating_map = {
        "ONE": 1,
        "TWO": 2,
        "THREE": 3,
        "FOUR": 4,
        "FIVE": 5
    }
    return rating_map.get(rating_string, 3)
