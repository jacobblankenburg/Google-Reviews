"""
Background job scheduler for periodic tasks.
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
import logging

from database import db
from services.google import (
    fetch_reviews,
    get_valid_access_token,
    parse_google_review,
    convert_star_rating,
    refresh_access_token
)
from services.ai import generate_review_response
from services.email import send_review_notification

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = AsyncIOScheduler()


async def sync_all_reviews():
    """
    Background job to sync reviews for all active users.
    Runs every 15 minutes.
    """
    try:
        logger.info("Starting background review sync job")

        # Get all active users with valid tokens
        users = await db.get_active_users()

        if not users:
            logger.info("No active users found")
            return

        logger.info(f"Processing {len(users)} active users")

        total_new_reviews = 0

        for user in users:
            try:
                user_id = user["id"]
                email = user["email"]
                plan = user.get("plan", "free")
                reviews_this_month = user.get("reviews_this_month", 0)

                # Check plan limits
                plan_limits = {
                    "free": 5,
                    "starter": 20,
                    "pro": float('inf'),
                    "enterprise": float('inf')
                }

                limit = plan_limits.get(plan, 5)

                # Skip if user has reached their limit
                if reviews_this_month >= limit:
                    logger.info(f"User {user_id} has reached their limit of {limit} reviews")
                    continue

                # Get valid access token (will refresh if needed)
                access_token = await get_valid_access_token(user)

                if not access_token:
                    logger.warning(f"Could not get valid access token for user {user_id}")
                    continue

                # Get user's locations
                locations = await db.get_locations_by_user(user_id)

                if not locations:
                    logger.info(f"No locations found for user {user_id}")
                    continue

                # Fetch reviews for each location
                for location in locations:
                    try:
                        google_reviews = await fetch_reviews(
                            access_token,
                            location["google_location_id"]
                        )

                        for google_review in google_reviews:
                            # Check if we already have this review
                            parsed = parse_google_review(google_review)
                            existing = await db.get_review_by_google_id(parsed["google_review_id"])

                            if existing:
                                continue

                            # Check limit again
                            if reviews_this_month >= limit:
                                logger.info(f"User {user_id} reached limit during processing")
                                break

                            # Convert star rating
                            star_rating = convert_star_rating(parsed["star_rating"])

                            # Generate AI response
                            ai_response = await generate_review_response(
                                business_name=location["name"],
                                business_category=location.get("category", "business"),
                                business_address=location.get("address", ""),
                                tone=location.get("tone", "professional"),
                                custom_instructions=location.get("custom_instructions"),
                                reviewer_name=parsed.get("reviewer_name", "Customer"),
                                star_rating=star_rating,
                                review_text=parsed.get("review_text", "")
                            )

                            # Create review in database
                            review_data = {
                                "location_id": location["id"],
                                "google_review_id": parsed["google_review_id"],
                                "reviewer_name": parsed.get("reviewer_name"),
                                "star_rating": star_rating,
                                "review_text": parsed.get("review_text"),
                                "review_time": parsed.get("review_time"),
                                "ai_response": ai_response,
                                "response_status": "pending"
                            }

                            review = await db.create_review(review_data)

                            if review:
                                total_new_reviews += 1

                                # Increment usage counter
                                await db.increment_reviews_this_month(user_id)
                                reviews_this_month += 1

                                # Send email notification
                                await send_review_notification(
                                    to_email=email,
                                    business_name=location["name"],
                                    review=review_data,
                                    ai_response=ai_response,
                                    review_id=review["id"]
                                )

                                logger.info(f"Created new review {review['id']} for location {location['name']}")

                    except Exception as e:
                        logger.error(f"Error processing location {location['id']}: {e}")
                        continue

            except Exception as e:
                logger.error(f"Error processing user {user.get('id', 'unknown')}: {e}")
                continue

        logger.info(f"Background review sync completed. Total new reviews: {total_new_reviews}")

    except Exception as e:
        logger.error(f"Error in background review sync job: {e}")


async def refresh_expiring_tokens():
    """
    Background job to refresh tokens expiring in the next hour.
    Runs every 30 minutes.
    """
    try:
        logger.info("Starting token refresh job")

        # Get users with tokens expiring in the next hour
        users = await db.get_users_with_expiring_tokens(hours=1)

        if not users:
            logger.info("No tokens need refreshing")
            return

        logger.info(f"Refreshing tokens for {len(users)} users")

        refreshed_count = 0

        for user in users:
            try:
                user_id = user["id"]
                refresh_token = user.get("google_refresh_token")

                if not refresh_token:
                    logger.warning(f"No refresh token for user {user_id}")
                    continue

                # Refresh the token
                token_data = await refresh_access_token(refresh_token)

                if not token_data:
                    logger.error(f"Failed to refresh token for user {user_id}")
                    continue

                # Update user tokens
                new_access_token = token_data["access_token"]
                expires_at = datetime.utcnow() + timedelta(seconds=token_data["expires_in"])

                success = await db.update_user_tokens(
                    user_id=user_id,
                    access_token=new_access_token,
                    refresh_token=refresh_token,
                    expires_at=expires_at
                )

                if success:
                    refreshed_count += 1
                    logger.info(f"Refreshed token for user {user_id}")

            except Exception as e:
                logger.error(f"Error refreshing token for user {user.get('id', 'unknown')}: {e}")
                continue

        logger.info(f"Token refresh job completed. Refreshed {refreshed_count} tokens")

    except Exception as e:
        logger.error(f"Error in token refresh job: {e}")


async def reset_monthly_counters():
    """
    Background job to reset monthly review counters on billing cycle.
    Runs daily at midnight.
    """
    try:
        logger.info("Starting monthly counter reset job")

        # Get all users
        users = await db.get_active_users()

        if not users:
            logger.info("No users found")
            return

        today = datetime.utcnow().date()
        reset_count = 0

        for user in users:
            try:
                user_id = user["id"]
                billing_cycle_start = user.get("billing_cycle_start")

                if not billing_cycle_start:
                    # Set initial billing cycle start if not set
                    billing_cycle_start = today
                    await db.create_or_update_user({
                        "id": user_id,
                        "billing_cycle_start": billing_cycle_start.isoformat()
                    })

                # Check if it's been a month since billing cycle start
                if isinstance(billing_cycle_start, str):
                    billing_cycle_start = datetime.fromisoformat(billing_cycle_start).date()

                # Reset if a month has passed (approximately)
                days_since_start = (today - billing_cycle_start).days

                if days_since_start >= 30:
                    # Reset counter and update billing cycle start
                    await db.create_or_update_user({
                        "id": user_id,
                        "reviews_this_month": 0,
                        "billing_cycle_start": today.isoformat()
                    })

                    reset_count += 1
                    logger.info(f"Reset monthly counter for user {user_id}")

            except Exception as e:
                logger.error(f"Error resetting counter for user {user.get('id', 'unknown')}: {e}")
                continue

        logger.info(f"Monthly counter reset completed. Reset {reset_count} users")

    except Exception as e:
        logger.error(f"Error in monthly counter reset job: {e}")


def start_scheduler():
    """
    Start the background job scheduler.
    """
    logger.info("Starting background job scheduler")

    # Job 1: Sync reviews every 15 minutes
    scheduler.add_job(
        sync_all_reviews,
        trigger=IntervalTrigger(minutes=15),
        id="sync_reviews",
        name="Sync reviews from Google",
        replace_existing=True
    )

    # Job 2: Refresh tokens every 30 minutes
    scheduler.add_job(
        refresh_expiring_tokens,
        trigger=IntervalTrigger(minutes=30),
        id="refresh_tokens",
        name="Refresh expiring tokens",
        replace_existing=True
    )

    # Job 3: Reset monthly counters daily at midnight
    scheduler.add_job(
        reset_monthly_counters,
        trigger=IntervalTrigger(hours=24),
        id="reset_counters",
        name="Reset monthly review counters",
        replace_existing=True
    )

    scheduler.start()
    logger.info("Background job scheduler started successfully")


def stop_scheduler():
    """
    Stop the background job scheduler.
    """
    logger.info("Stopping background job scheduler")
    scheduler.shutdown()
    logger.info("Background job scheduler stopped")
