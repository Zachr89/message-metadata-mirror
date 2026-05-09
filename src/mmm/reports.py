"""Weekly privacy report generation."""

from datetime import datetime, timedelta
from typing import Dict, Any, List
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from .models import MetadataCapture


async def generate_weekly_report(db: AsyncSession) -> Dict[str, Any]:
    """Generate weekly privacy report showing what was leaked."""
    week_ago = datetime.utcnow() - timedelta(days=7)
    
    # Get all captures from last week
    result = await db.execute(
        select(MetadataCapture)
        .where(MetadataCapture.timestamp >= week_ago)
        .order_by(MetadataCapture.timestamp.desc())
    )
    captures = result.scalars().all()
    
    # Aggregate by app
    app_stats = {}
    for capture in captures:
        app = capture.app_name
        if app not in app_stats:
            app_stats[app] = {
                'total_requests': 0,
                'unique_contacts': set(),
                'encrypted_requests': 0,
                'high_exposure_count': 0,
                'device_fingerprints': set(),
            }
        
        app_stats[app]['total_requests'] += 1
        
        if capture.contact_identifier:
            app_stats[app]['unique_contacts'].add(capture.contact_identifier)
        
        if capture.is_e2e_encrypted:
            app_stats[app]['encrypted_requests'] += 1
        
        if capture.metadata_exposure_level == 'high':
            app_stats[app]['high_exposure_count'] += 1
        
        if capture.device_fingerprint:
            # Use a stable representation of the fingerprint
            fp_str = str(sorted(capture.device_fingerprint.items()))
            app_stats[app]['device_fingerprints'].add(fp_str)
    
    # Convert sets to counts
    for app in app_stats:
        app_stats[app]['unique_contacts'] = len(app_stats[app]['unique_contacts'])
        app_stats[app]['unique_fingerprints'] = len(app_stats[app]['device_fingerprints'])
        del app_stats[app]['device_fingerprints']  # Don't expose in report
    
    # Calculate overall privacy score
    total_requests = sum(stats['total_requests'] for stats in app_stats.values())
    total_high_exposure = sum(stats['high_exposure_count'] for stats in app_stats.values())
    
    privacy_score = 100
    if total_requests > 0:
        exposure_ratio = total_high_exposure / total_requests
        privacy_score = max(0, int(100 - (exposure_ratio * 100)))
    
    return {
        'period': {
            'start': week_ago.isoformat(),
            'end': datetime.utcnow().isoformat(),
        },
        'privacy_score': privacy_score,
        'total_captures': len(captures),
        'apps': app_stats,
        'summary': {
            'most_leaky_app': max(app_stats.items(), key=lambda x: x[1]['high_exposure_count'])[0] if app_stats else None,
            'total_unique_contacts_exposed': sum(stats['unique_contacts'] for stats in app_stats.values()),
        }
    }
