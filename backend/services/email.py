"""
Email notification service using Resend.
"""
import resend
from typing import Dict, Any
from config import settings
import logging

logger = logging.getLogger(__name__)

# Initialize Resend
resend.api_key = settings.resend_api_key


async def send_review_notification(
    to_email: str,
    business_name: str,
    review: Dict[str, Any],
    ai_response: str,
    review_id: str
) -> bool:
    """
    Send email notification for a new review.

    Args:
        to_email: Recipient email address
        business_name: Name of the business
        review: Review data dictionary
        ai_response: Generated AI response
        review_id: Review ID for dashboard link

    Returns:
        True if sent successfully, False otherwise
    """
    try:
        reviewer_name = review.get("reviewer_name", "A customer")
        star_rating = review.get("star_rating", 0)
        review_text = review.get("review_text", "(No written review, just a star rating)")

        # Build star rating display
        stars = "⭐" * star_rating

        # Create email HTML
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>New Review for {business_name}</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <div style="background-color: #f8f9fa; padding: 30px; border-radius: 10px;">
        <h1 style="color: #2c3e50; margin-top: 0;">New Review for {business_name}</h1>

        <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #4CAF50;">
            <p style="margin: 0 0 10px 0;"><strong>{reviewer_name}</strong> left a {star_rating}-star review:</p>
            <p style="font-size: 18px; margin: 5px 0;">{stars}</p>
            <p style="font-style: italic; color: #555; margin: 10px 0;">"{review_text}"</p>
        </div>

        <h3 style="color: #2c3e50;">AI-Generated Response:</h3>
        <div style="background: #e8f5e9; padding: 20px; border-radius: 8px; margin: 20px 0;">
            <p style="margin: 0; font-size: 15px;">{ai_response}</p>
        </div>

        <div style="text-align: center; margin: 30px 0;">
            <a href="{settings.app_url}/dashboard/reviews/{review_id}"
               style="display: inline-block; background: #4CAF50; color: white; padding: 14px 28px; text-decoration: none; border-radius: 6px; font-weight: bold; margin: 0 5px;">
                Approve & Post
            </a>
            <a href="{settings.app_url}/dashboard/reviews/{review_id}?edit=true"
               style="display: inline-block; background: #2196F3; color: white; padding: 14px 28px; text-decoration: none; border-radius: 6px; font-weight: bold; margin: 0 5px;">
                Edit Response
            </a>
        </div>

        <hr style="border: none; border-top: 1px solid #ddd; margin: 30px 0;">

        <p style="color: #666; font-size: 13px; text-align: center;">
            Review Pulse - AI-Powered Review Responses<br>
            <a href="{settings.app_url}/dashboard/settings" style="color: #4CAF50; text-decoration: none;">Manage Settings</a> |
            <a href="{settings.app_url}/dashboard" style="color: #4CAF50; text-decoration: none;">View Dashboard</a>
        </p>
    </div>
</body>
</html>
"""

        # Plain text version
        text_content = f"""
New Review for {business_name}

{reviewer_name} left a {star_rating}-star review:
{stars}

"{review_text}"

AI-Generated Response:
{ai_response}

Approve & Post: {settings.app_url}/dashboard/reviews/{review_id}
Edit Response: {settings.app_url}/dashboard/reviews/{review_id}?edit=true

---
Review Pulse - AI-Powered Review Responses
"""

        logger.info(f"Sending email notification to {to_email} for review {review_id}")

        # Send email using Resend
        params = {
            "from": settings.from_email,
            "to": [to_email],
            "subject": f"New {star_rating}-star review for {business_name}",
            "html": html_content,
            "text": text_content
        }

        email = resend.Emails.send(params)
        logger.info(f"Email sent successfully: {email}")

        return True

    except Exception as e:
        logger.error(f"Error sending email notification: {e}")
        return False


async def send_welcome_email(to_email: str, user_name: str = None) -> bool:
    """
    Send welcome email to new users.

    Args:
        to_email: Recipient email address
        user_name: Optional user name

    Returns:
        True if sent successfully, False otherwise
    """
    try:
        greeting = f"Hi {user_name}" if user_name else "Welcome"

        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Welcome to Review Pulse</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <div style="background-color: #f8f9fa; padding: 30px; border-radius: 10px;">
        <h1 style="color: #2c3e50; margin-top: 0;">{greeting}!</h1>

        <p>Welcome to Review Pulse! We're excited to help you never miss a review again.</p>

        <h3 style="color: #2c3e50;">Here's what happens next:</h3>
        <ol style="color: #555;">
            <li><strong>Connect your Google Business Profile</strong> - We'll sync your business locations</li>
            <li><strong>We'll monitor for new reviews</strong> - Every 15 minutes, we check for new reviews</li>
            <li><strong>Get AI-generated responses</strong> - Review each response and approve with one click</li>
        </ol>

        <div style="text-align: center; margin: 30px 0;">
            <a href="{settings.app_url}/dashboard"
               style="display: inline-block; background: #4CAF50; color: white; padding: 14px 28px; text-decoration: none; border-radius: 6px; font-weight: bold;">
                Go to Dashboard
            </a>
        </div>

        <hr style="border: none; border-top: 1px solid #ddd; margin: 30px 0;">

        <p style="color: #666; font-size: 13px; text-align: center;">
            Need help? Reply to this email or visit our <a href="{settings.app_url}/help" style="color: #4CAF50;">help center</a>
        </p>
    </div>
</body>
</html>
"""

        text_content = f"""
{greeting}!

Welcome to Review Pulse! We're excited to help you never miss a review again.

Here's what happens next:
1. Connect your Google Business Profile - We'll sync your business locations
2. We'll monitor for new reviews - Every 15 minutes, we check for new reviews
3. Get AI-generated responses - Review each response and approve with one click

Go to Dashboard: {settings.app_url}/dashboard

Need help? Reply to this email or visit our help center.
"""

        logger.info(f"Sending welcome email to {to_email}")

        params = {
            "from": settings.from_email,
            "to": [to_email],
            "subject": "Welcome to Review Pulse!",
            "html": html_content,
            "text": text_content
        }

        email = resend.Emails.send(params)
        logger.info(f"Welcome email sent successfully: {email}")

        return True

    except Exception as e:
        logger.error(f"Error sending welcome email: {e}")
        return False
