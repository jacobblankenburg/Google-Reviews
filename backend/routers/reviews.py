"""
Reviews router for managing reviews and responses.
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import logging

from database import db
from services.google import (
    fetch_reviews,
    get_valid_access_token,
    parse_google_review,
    convert_star_rating,
    post_review_response
)
from services.ai import generate_review_response
from services.email import send_review_notification

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reviews", tags=["reviews"])


class ReviewResponse(BaseModel):
    id: str
    location_id: str
    google_review_id: str
    reviewer_name: Optional[str] = None
    star_rating: int
    review_text: Optional[str] = None
    review_time: Optional[str] = None
    ai_response: Optional[str] = None
    response_status: str
    posted_response: Optional[str] = None
    posted_at: Optional[str] = None
    created_at: str
    updated_at: str


class EditResponseRequest(BaseModel):
    ai_response: str
    auto_approve: bool = False


class ApproveReviewRequest(BaseModel):
    custom_response: Optional[str] = None


@router.get("/", response_model=List[ReviewResponse])
async def get_reviews(
    user_id: str = Query(..., description="User ID"),
    location_id: Optional[str] = Query(None, description="Filter by location ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    Get reviews with optional filters.
    """
    try:
        # Verify user exists
        user = await db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # If location_id is provided, verify it belongs to the user
        if location_id:
            location = await db.get_location(location_id)
            if not location or location["user_id"] != user_id:
                raise HTTPException(status_code=403, detail="Access denied to this location")

        reviews = await db.get_reviews(
            location_id=location_id,
            status=status,
            limit=limit,
            offset=offset
        )

        return reviews

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting reviews: {e}")
        raise HTTPException(status_code=500, detail="Failed to get reviews")


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(review_id: str):
    """
    Get a specific review by ID.
    """
    try:
        review = await db.get_review(review_id)

        if not review:
            raise HTTPException(status_code=404, detail="Review not found")

        return review

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting review: {e}")
        raise HTTPException(status_code=500, detail="Failed to get review")


@router.post("/sync")
async def sync_reviews(user_id: str = Query(..., description="User ID")):
    """
    Sync reviews from Google Business Profile for all user locations.
    Generates AI responses for new reviews and sends email notifications.
    """
    try:
        # Get user
        user = await db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Check usage limits
        plan = user.get("plan", "free")
        reviews_this_month = user.get("reviews_this_month", 0)

        # Plan limits
        plan_limits = {
            "free": 5,
            "starter": 20,
            "pro": float('inf'),
            "enterprise": float('inf')
        }

        limit = plan_limits.get(plan, 5)

        # Get valid access token
        access_token = await get_valid_access_token(user)
        if not access_token:
            raise HTTPException(status_code=401, detail="Failed to get valid access token")

        # Get user's locations
        locations = await db.get_locations_by_user(user_id)

        if not locations:
            return {
                "message": "No locations found. Please sync locations first.",
                "new_reviews": 0
            }

        new_reviews_count = 0
        new_reviews = []

        # Fetch reviews for each location
        for location in locations:
            google_reviews = await fetch_reviews(access_token, location["google_location_id"])

            for google_review in google_reviews:
                # Check if we already have this review
                parsed = parse_google_review(google_review)
                existing = await db.get_review_by_google_id(parsed["google_review_id"])

                if existing:
                    continue

                # Check if user has reached their limit
                if reviews_this_month >= limit:
                    logger.warning(f"User {user_id} has reached their monthly limit of {limit} reviews")
                    return {
                        "message": f"Monthly limit reached ({limit} reviews). Please upgrade your plan.",
                        "new_reviews": new_reviews_count,
                        "limit_reached": True
                    }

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
                    new_reviews.append(review)
                    new_reviews_count += 1

                    # Increment usage counter
                    await db.increment_reviews_this_month(user_id)
                    reviews_this_month += 1

                    # Send email notification
                    await send_review_notification(
                        to_email=user["email"],
                        business_name=location["name"],
                        review=review_data,
                        ai_response=ai_response,
                        review_id=review["id"]
                    )

        logger.info(f"Synced {new_reviews_count} new reviews for user {user_id}")

        return {
            "message": f"Successfully synced {new_reviews_count} new reviews",
            "new_reviews": new_reviews_count,
            "reviews": new_reviews
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing reviews: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to sync reviews: {str(e)}")


@router.post("/{review_id}/approve")
async def approve_review(review_id: str, request: ApproveReviewRequest = None):
    """
    Approve and post a review response to Google.
    """
    try:
        # Get review
        review = await db.get_review(review_id)
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")

        # Get location
        location = await db.get_location(review["location_id"])
        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        # Get user
        user = await db.get_user(location["user_id"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Get valid access token
        access_token = await get_valid_access_token(user)
        if not access_token:
            raise HTTPException(status_code=401, detail="Failed to get valid access token")

        # Determine which response to post
        response_text = request.custom_response if request and request.custom_response else review["ai_response"]

        # Post response to Google
        result = await post_review_response(
            access_token=access_token,
            review_name=review["google_review_id"],
            response_text=response_text
        )

        if not result:
            raise HTTPException(status_code=500, detail="Failed to post response to Google")

        # Update review in database
        updates = {
            "response_status": "posted",
            "posted_response": response_text,
            "posted_at": datetime.utcnow().isoformat()
        }

        success = await db.update_review(review_id, updates)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to update review status")

        # Get updated review
        updated_review = await db.get_review(review_id)
        return updated_review

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error approving review: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to approve review: {str(e)}")


@router.post("/{review_id}/edit")
async def edit_response(review_id: str, request: EditResponseRequest):
    """
    Edit the AI-generated response.
    Optionally auto-approve and post after editing.
    """
    try:
        # Get review
        review = await db.get_review(review_id)
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")

        # Update AI response
        updates = {
            "ai_response": request.ai_response,
            "response_status": "edited"
        }

        success = await db.update_review(review_id, updates)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to update review")

        # If auto_approve, post the response
        if request.auto_approve:
            approve_request = ApproveReviewRequest(custom_response=request.ai_response)
            return await approve_review(review_id, approve_request)

        # Get updated review
        updated_review = await db.get_review(review_id)
        return updated_review

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error editing review response: {e}")
        raise HTTPException(status_code=500, detail="Failed to edit review response")


@router.post("/{review_id}/skip")
async def skip_review(review_id: str):
    """
    Mark a review as skipped (no response needed).
    """
    try:
        # Get review
        review = await db.get_review(review_id)
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")

        # Update review status
        updates = {"response_status": "skipped"}
        success = await db.update_review(review_id, updates)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to update review")

        # Get updated review
        updated_review = await db.get_review(review_id)
        return updated_review

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error skipping review: {e}")
        raise HTTPException(status_code=500, detail="Failed to skip review")


@router.post("/{review_id}/regenerate")
async def regenerate_response(review_id: str):
    """
    Regenerate the AI response for a review.
    """
    try:
        # Get review
        review = await db.get_review(review_id)
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")

        # Get location
        location = await db.get_location(review["location_id"])
        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        # Generate new AI response
        new_response = await generate_review_response(
            business_name=location["name"],
            business_category=location.get("category", "business"),
            business_address=location.get("address", ""),
            tone=location.get("tone", "professional"),
            custom_instructions=location.get("custom_instructions"),
            reviewer_name=review.get("reviewer_name", "Customer"),
            star_rating=review["star_rating"],
            review_text=review.get("review_text", "")
        )

        # Update review
        updates = {
            "ai_response": new_response,
            "response_status": "pending"
        }

        success = await db.update_review(review_id, updates)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to update review")

        # Get updated review
        updated_review = await db.get_review(review_id)
        return updated_review

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error regenerating review response: {e}")
        raise HTTPException(status_code=500, detail="Failed to regenerate response")
