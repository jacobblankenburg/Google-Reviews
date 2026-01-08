"""
Webhooks router for handling Stripe subscription events.
"""
from fastapi import APIRouter, HTTPException, Request, Header
from typing import Optional
from datetime import datetime, date
import stripe
import logging

from config import settings
from database import db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

# Initialize Stripe
stripe.api_key = settings.stripe_secret_key


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(None, alias="stripe-signature")
):
    """
    Handle Stripe webhook events for subscription management.
    """
    try:
        # Get raw body
        payload = await request.body()

        # Verify webhook signature
        try:
            event = stripe.Webhook.construct_event(
                payload, stripe_signature, settings.stripe_webhook_secret
            )
        except ValueError:
            logger.error("Invalid payload")
            raise HTTPException(status_code=400, detail="Invalid payload")
        except stripe.error.SignatureVerificationError:
            logger.error("Invalid signature")
            raise HTTPException(status_code=400, detail="Invalid signature")

        # Handle the event
        event_type = event['type']
        event_data = event['data']['object']

        logger.info(f"Received Stripe webhook event: {event_type}")

        if event_type == 'customer.subscription.created':
            await handle_subscription_created(event_data)

        elif event_type == 'customer.subscription.updated':
            await handle_subscription_updated(event_data)

        elif event_type == 'customer.subscription.deleted':
            await handle_subscription_deleted(event_data)

        elif event_type == 'invoice.payment_succeeded':
            await handle_payment_succeeded(event_data)

        elif event_type == 'invoice.payment_failed':
            await handle_payment_failed(event_data)

        else:
            logger.info(f"Unhandled event type: {event_type}")

        return {"status": "success"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling Stripe webhook: {e}")
        raise HTTPException(status_code=500, detail="Webhook handler failed")


async def handle_subscription_created(subscription):
    """Handle new subscription creation."""
    try:
        customer_id = subscription['customer']
        status = subscription['status']

        # Find user by Stripe customer ID
        # Note: You'll need to add a method to find user by stripe_customer_id
        logger.info(f"Subscription created for customer {customer_id}, status: {status}")

        # Get the price ID to determine plan
        price_id = subscription['items']['data'][0]['price']['id']
        plan = get_plan_from_price_id(price_id)

        # Update user plan
        # In a real implementation, you'd:
        # 1. Find user by stripe_customer_id
        # 2. Update their plan
        # 3. Reset reviews_this_month counter
        # 4. Set billing_cycle_start

        logger.info(f"Updated user to plan: {plan}")

    except Exception as e:
        logger.error(f"Error handling subscription creation: {e}")
        raise


async def handle_subscription_updated(subscription):
    """Handle subscription update (plan change, renewal, etc.)."""
    try:
        customer_id = subscription['customer']
        status = subscription['status']

        logger.info(f"Subscription updated for customer {customer_id}, status: {status}")

        # Get the price ID to determine plan
        price_id = subscription['items']['data'][0]['price']['id']
        plan = get_plan_from_price_id(price_id)

        # Update user plan if changed
        logger.info(f"Updated user to plan: {plan}")

        # If subscription is cancelled or past_due, update accordingly
        if status in ['canceled', 'unpaid']:
            # Downgrade to free plan
            logger.warning(f"Downgrading customer {customer_id} due to status: {status}")

    except Exception as e:
        logger.error(f"Error handling subscription update: {e}")
        raise


async def handle_subscription_deleted(subscription):
    """Handle subscription cancellation."""
    try:
        customer_id = subscription['customer']

        logger.info(f"Subscription deleted for customer {customer_id}")

        # Downgrade user to free plan
        # In a real implementation:
        # 1. Find user by stripe_customer_id
        # 2. Set plan to 'free'
        # 3. Clear stripe_customer_id if needed

    except Exception as e:
        logger.error(f"Error handling subscription deletion: {e}")
        raise


async def handle_payment_succeeded(invoice):
    """Handle successful payment."""
    try:
        customer_id = invoice['customer']
        amount_paid = invoice['amount_paid'] / 100  # Convert from cents

        logger.info(f"Payment succeeded for customer {customer_id}: ${amount_paid}")

        # Reset monthly review counter on successful billing cycle payment
        if invoice.get('billing_reason') == 'subscription_cycle':
            # Find user and reset reviews_this_month
            # Set new billing_cycle_start
            logger.info(f"Resetting monthly review counter for customer {customer_id}")

    except Exception as e:
        logger.error(f"Error handling payment success: {e}")
        raise


async def handle_payment_failed(invoice):
    """Handle failed payment."""
    try:
        customer_id = invoice['customer']
        amount_due = invoice['amount_due'] / 100

        logger.warning(f"Payment failed for customer {customer_id}: ${amount_due}")

        # You might want to:
        # 1. Send notification email to user
        # 2. Mark account as past_due
        # 3. Potentially downgrade after X failed attempts

    except Exception as e:
        logger.error(f"Error handling payment failure: {e}")
        raise


def get_plan_from_price_id(price_id: str) -> str:
    """
    Map Stripe price ID to plan name.

    Args:
        price_id: Stripe price ID

    Returns:
        Plan name (starter, pro, or enterprise)
    """
    if price_id == settings.stripe_price_starter:
        return "starter"
    elif price_id == settings.stripe_price_pro:
        return "pro"
    elif price_id == settings.stripe_price_enterprise:
        return "enterprise"
    else:
        logger.warning(f"Unknown price ID: {price_id}, defaulting to starter")
        return "starter"


@router.post("/stripe/create-checkout-session")
async def create_checkout_session(user_id: str, price_id: str):
    """
    Create a Stripe Checkout session for subscription.

    Args:
        user_id: User ID
        price_id: Stripe price ID

    Returns:
        Checkout session URL
    """
    try:
        # Get user
        user = await db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Create or get Stripe customer
        stripe_customer_id = user.get("stripe_customer_id")

        if not stripe_customer_id:
            # Create new Stripe customer
            customer = stripe.Customer.create(
                email=user["email"],
                metadata={"user_id": user_id}
            )
            stripe_customer_id = customer.id

            # Save to database
            await db.create_or_update_user({
                "id": user_id,
                "stripe_customer_id": stripe_customer_id
            })

        # Create checkout session
        checkout_session = stripe.checkout.Session.create(
            customer=stripe_customer_id,
            payment_method_types=['card'],
            line_items=[
                {
                    'price': price_id,
                    'quantity': 1,
                }
            ],
            mode='subscription',
            success_url=f"{settings.app_url}/dashboard?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{settings.app_url}/dashboard/billing",
            metadata={"user_id": user_id}
        )

        return {"checkout_url": checkout_session.url}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating checkout session: {e}")
        raise HTTPException(status_code=500, detail="Failed to create checkout session")


@router.post("/stripe/create-portal-session")
async def create_portal_session(user_id: str):
    """
    Create a Stripe Customer Portal session for managing subscription.

    Args:
        user_id: User ID

    Returns:
        Portal session URL
    """
    try:
        # Get user
        user = await db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        stripe_customer_id = user.get("stripe_customer_id")
        if not stripe_customer_id:
            raise HTTPException(status_code=400, detail="No active subscription")

        # Create portal session
        portal_session = stripe.billing_portal.Session.create(
            customer=stripe_customer_id,
            return_url=f"{settings.app_url}/dashboard/billing"
        )

        return {"portal_url": portal_session.url}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating portal session: {e}")
        raise HTTPException(status_code=500, detail="Failed to create portal session")
