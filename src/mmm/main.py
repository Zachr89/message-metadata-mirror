"""Main FastAPI application for Message Metadata Mirror."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from .database import init_db, get_db
from .models import MetadataCapture
from .proxy import ProxyManager
from .reports import generate_weekly_report
from .stripe_integration import create_checkout_session, handle_webhook, success_page, cancel_page


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and proxy on startup."""
    await init_db()
    proxy_manager = ProxyManager()
    app.state.proxy = proxy_manager
    await proxy_manager.start()
    yield
    await proxy_manager.stop()


app = FastAPI(
    title="Message Metadata Mirror",
    description="See what your messaging apps leak about you",
    version="0.1.0",
    lifespan=lifespan,
)

# Templates and static files
templates_dir = Path(__file__).parent / "templates"
static_dir = Path(__file__).parent / "static"
templates = Jinja2Templates(directory=str(templates_dir))

if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, db: AsyncSession = Depends(get_db)):
    """Main dashboard showing recent captures and stats."""
    from sqlalchemy import select, func
    from datetime import datetime, timedelta

    # Get recent captures (last 100)
    result = await db.execute(
        select(MetadataCapture)
        .order_by(MetadataCapture.timestamp.desc())
        .limit(100)
    )
    captures = result.scalars().all()

    # Get stats for last 7 days
    week_ago = datetime.utcnow() - timedelta(days=7)
    stats_result = await db.execute(
        select(
            MetadataCapture.app_name,
            func.count(MetadataCapture.id).label('count'),
            func.count(func.distinct(MetadataCapture.contact_identifier)).label('unique_contacts')
        )
        .where(MetadataCapture.timestamp >= week_ago)
        .group_by(MetadataCapture.app_name)
    )
    stats = [{"app": row.app_name, "count": row.count, "contacts": row.unique_contacts} 
             for row in stats_result.all()]

    # Privacy score calculation (simplified)
    total_leaks = sum(s['count'] for s in stats)
    privacy_score = max(0, 100 - (total_leaks // 10))  # Decrease score by leak frequency

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "captures": captures[:20],  # Show only 20 on main page
            "stats": stats,
            "privacy_score": privacy_score,
            "total_captures": len(captures),
        }
    )


@app.get("/captures", response_class=HTMLResponse)
async def captures_list(request: Request, db: AsyncSession = Depends(get_db)):
    """Full list of captured metadata."""
    from sqlalchemy import select

    result = await db.execute(
        select(MetadataCapture).order_by(MetadataCapture.timestamp.desc()).limit(500)
    )
    captures = result.scalars().all()

    return templates.TemplateResponse(
        "captures.html",
        {"request": request, "captures": captures}
    )


@app.get("/report/weekly")
async def weekly_report(db: AsyncSession = Depends(get_db)):
    """Generate and download weekly privacy report."""
    report_data = await generate_weekly_report(db)
    
    # For now, return JSON; could generate PDF with reportlab
    return report_data


@app.get("/setup", response_class=HTMLResponse)
async def setup_guide(request: Request):
    """Setup instructions for CA certificate installation."""
    return templates.TemplateResponse(
        "setup.html",
        {
            "request": request,
            "ca_cert_path": "~/.mitmproxy/mitmproxy-ca-cert.pem",
            "proxy_port": os.getenv("PROXY_PORT", "8080"),
        }
    )


@app.get("/privacy-mode")
async def toggle_privacy_mode(request: Request):
    """Toggle routing through privacy-enhanced exit nodes."""
    proxy = request.app.state.proxy
    current_mode = await proxy.toggle_privacy_mode()
    return {"privacy_mode": current_mode, "message": f"Privacy mode {'enabled' if current_mode else 'disabled'}"}


# Stripe monetization endpoints
@app.post("/create-checkout-session")
async def checkout(request: Request):
    """Create Stripe checkout session for premium features."""
    return await create_checkout_session(request)


@app.get("/success")
async def success(request: Request):
    """Payment success page."""
    return await success_page(request)


@app.get("/cancel")
async def cancel(request: Request):
    """Payment cancelled page."""
    return await cancel_page(request)


@app.post("/webhook")
async def webhook(request: Request):
    """Stripe webhook handler."""
    return await handle_webhook(request)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "proxy_running": True}
