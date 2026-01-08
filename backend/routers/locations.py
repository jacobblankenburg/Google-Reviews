"""
Locations router for managing business locations.
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import logging

from database import db
from services.google import fetch_locations, get_valid_access_token, parse_google_location

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/locations", tags=["locations"])


class LocationResponse(BaseModel):
    id: str
    user_id: str
    google_location_id: str
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    category: Optional[str] = None
    tone: str = "professional"
    custom_instructions: Optional[str] = None
    created_at: str


class UpdateLocationRequest(BaseModel):
    tone: Optional[str] = None
    custom_instructions: Optional[str] = None


@router.get("/", response_model=List[LocationResponse])
async def get_locations(user_id: str = Query(..., description="User ID")):
    """
    Get all locations for a user.
    """
    try:
        locations = await db.get_locations_by_user(user_id)
        return locations

    except Exception as e:
        logger.error(f"Error getting locations: {e}")
        raise HTTPException(status_code=500, detail="Failed to get locations")


@router.get("/{location_id}", response_model=LocationResponse)
async def get_location(location_id: str):
    """
    Get a specific location by ID.
    """
    try:
        location = await db.get_location(location_id)

        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        return location

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting location: {e}")
        raise HTTPException(status_code=500, detail="Failed to get location")


@router.post("/sync")
async def sync_locations(user_id: str = Query(..., description="User ID")):
    """
    Sync locations from Google Business Profile.
    Fetches all locations from Google and upserts them to the database.
    """
    try:
        # Get user
        user = await db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Get valid access token
        access_token = await get_valid_access_token(user)
        if not access_token:
            raise HTTPException(status_code=401, detail="Failed to get valid access token")

        # Fetch locations from Google
        logger.info(f"Syncing locations for user {user_id}")
        google_locations = await fetch_locations(access_token)

        if not google_locations:
            logger.warning(f"No locations found for user {user_id}")
            return {"message": "No locations found", "synced_count": 0}

        synced_count = 0
        locations = []

        # Create or update each location
        for google_location in google_locations:
            parsed = parse_google_location(google_location)

            location_data = {
                "user_id": user_id,
                "google_location_id": parsed["google_location_id"],
                "name": parsed["name"],
                "address": parsed.get("address"),
                "phone": parsed.get("phone"),
                "category": parsed.get("category")
            }

            location = await db.create_or_update_location(location_data)
            if location:
                locations.append(location)
                synced_count += 1

        logger.info(f"Synced {synced_count} locations for user {user_id}")

        return {
            "message": f"Successfully synced {synced_count} locations",
            "synced_count": synced_count,
            "locations": locations
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing locations: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to sync locations: {str(e)}")


@router.put("/{location_id}")
async def update_location(location_id: str, request: UpdateLocationRequest):
    """
    Update location settings (tone, custom instructions).
    """
    try:
        # Check if location exists
        location = await db.get_location(location_id)
        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        # Build updates dictionary
        updates = {}
        if request.tone is not None:
            # Validate tone
            valid_tones = ["professional", "friendly", "casual", "apologetic"]
            if request.tone not in valid_tones:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid tone. Must be one of: {', '.join(valid_tones)}"
                )
            updates["tone"] = request.tone

        if request.custom_instructions is not None:
            updates["custom_instructions"] = request.custom_instructions

        if not updates:
            raise HTTPException(status_code=400, detail="No updates provided")

        # Update location
        success = await db.update_location(location_id, updates)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to update location")

        # Get updated location
        updated_location = await db.get_location(location_id)
        return updated_location

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating location: {e}")
        raise HTTPException(status_code=500, detail="Failed to update location")


@router.delete("/{location_id}")
async def delete_location(location_id: str):
    """
    Delete a location (this will also cascade delete all reviews).
    """
    try:
        # Check if location exists
        location = await db.get_location(location_id)
        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        # In a real implementation, you'd delete the location here
        # For now, we'll return a message
        # Note: Supabase will handle cascade delete of reviews

        return {"message": "Location deletion not implemented yet"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting location: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete location")
