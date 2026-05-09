"""Stripe integration for premium features."""

import os
import stripe
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path

# Initialize Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))


async def create_checkout_session(request: Request):
    """Create a Stripe checkout session for premium tier."""
    try:
        # Get the base URL for redirects
        base_url = str(request.base_url).rstrip('/')
        
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'usd',
                        'unit_amount': 900,  # $9.00 in cents
                        'product_data': {
                            'name': 'Message Metadata Mirror Premium',
                            'description': 'Unlimited privacy reports, Tor routing, and export tools',
                        },
                        'recurring': {
                            'interval': 'month',
                        },
                    },
                    'quantity': 1,
                },
            ],
            mode='subscription',
            success_url=f'{base_url}/success?session_id={{CHECKOUT_SESSION_ID}}',
            cancel_url=f'{base_url}/cancel',
        )
        
        return RedirectResponse(url=checkout_session.url, status_code=303)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def success_page(request: Request):
    """Payment success page."""
    session_id = request.query_params.get('session_id')
    
    return templates.TemplateResponse(
        "success.html",
        {
            "request": request,
            "session_id": session_id,
        }
    )


async def cancel_page(request: Request):
    """Payment cancelled page."""
    return templates.TemplateResponse(
        "cancel.html",
        {"request": request}
    )


async def handle_webhook(request: Request):
    """Handle Stripe webhook events."""
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    
    # Handle subscription events
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        # Here you would activate premium features for the user
        # For now, just log it
        print(f"Subscription created: {session['id']}")
    
    elif event['type'] == 'customer.subscription.deleted':
        subscription = event['data']['object']
        # Deactivate premium features
        print(f"Subscription cancelled: {subscription['id']}")
    
    return {"status": "success"}
