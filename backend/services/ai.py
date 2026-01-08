"""
AI service for generating review responses using OpenAI GPT-4o.
"""
from openai import AsyncOpenAI
from typing import Optional
from config import settings
import logging

logger = logging.getLogger(__name__)

# Initialize OpenAI client
client = AsyncOpenAI(api_key=settings.openai_api_key)

# System prompt template as specified in the spec
SYSTEM_PROMPT = """You are a professional review response writer for {business_name}, a {business_category} located in {business_address}.

TONE: {tone}
{custom_instructions}

GUIDELINES:
1. Always thank the reviewer by name if provided
2. For positive reviews (4-5 stars): Express genuine gratitude, highlight specific points they mentioned, invite them back
3. For neutral reviews (3 stars): Thank them, acknowledge any concerns diplomatically, offer to improve
4. For negative reviews (1-2 stars): Apologize sincerely, don't be defensive, offer to make it right offline (provide contact if appropriate), keep it brief
5. Never argue or be defensive
6. Keep responses 2-4 sentences (50-100 words)
7. Don't use generic phrases like "We value your feedback"
8. Sound human, not corporate
9. Never mention competitors
10. Don't offer discounts or freebies publicly (this invites fake negative reviews)

Respond with ONLY the review response text. No explanations or alternatives."""

USER_PROMPT = """Generate a response for this review:

Reviewer: {reviewer_name}
Rating: {star_rating}/5 stars
Review: "{review_text}"

Response:"""


async def generate_review_response(
    business_name: str,
    business_category: str,
    business_address: str,
    tone: str,
    custom_instructions: Optional[str],
    reviewer_name: str,
    star_rating: int,
    review_text: str
) -> str:
    """
    Generate an AI response for a review using OpenAI GPT-4o.

    Args:
        business_name: Name of the business
        business_category: Category/type of business (e.g., "restaurant", "dentist")
        business_address: Business address
        tone: Desired tone (professional, friendly, casual, apologetic)
        custom_instructions: Optional custom instructions for response generation
        reviewer_name: Name of the reviewer
        star_rating: Star rating (1-5)
        review_text: The review text

    Returns:
        Generated response text
    """
    try:
        # Format system prompt with business details
        system_prompt = SYSTEM_PROMPT.format(
            business_name=business_name,
            business_category=business_category or "business",
            business_address=business_address or "your area",
            tone=tone.capitalize(),
            custom_instructions=custom_instructions or "No additional instructions."
        )

        # Format user prompt with review details
        user_prompt = USER_PROMPT.format(
            reviewer_name=reviewer_name or "this customer",
            star_rating=star_rating,
            review_text=review_text or "(No written review, just a star rating)"
        )

        logger.info(f"Generating response for {star_rating}-star review")

        # Call OpenAI API
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=200,
            temperature=0.7
        )

        generated_text = response.choices[0].message.content.strip()
        logger.info(f"Successfully generated response: {generated_text[:50]}...")

        return generated_text

    except Exception as e:
        logger.error(f"Error generating review response: {e}")
        # Return a safe fallback response
        return generate_fallback_response(reviewer_name, star_rating)


def generate_fallback_response(reviewer_name: Optional[str], star_rating: int) -> str:
    """
    Generate a simple fallback response if AI generation fails.

    Args:
        reviewer_name: Name of the reviewer
        star_rating: Star rating (1-5)

    Returns:
        Fallback response text
    """
    name = reviewer_name or "there"

    if star_rating >= 4:
        return f"Thank you {name} for your wonderful review! We're so glad you had a great experience with us. We look forward to seeing you again soon!"
    elif star_rating == 3:
        return f"Thank you {name} for taking the time to share your feedback. We appreciate your thoughts and are always working to improve. We hope to serve you better next time!"
    else:
        return f"Thank you {name} for your feedback. We're sorry we didn't meet your expectations. We'd love the opportunity to make this right. Please contact us directly so we can address your concerns."
