"""Request analyzers to identify messaging apps and extract metadata."""

from typing import Optional, Dict, Any
from mitmproxy import http
import re


# Known messaging app domains and patterns
APP_PATTERNS = {
    'WhatsApp': [
        r'.*\.whatsapp\.(com|net)',
        r'.*\.wa\.me',
    ],
    'Telegram': [
        r'.*\.telegram\.org',
        r'.*\.t\.me',
    ],
    'Signal': [
        r'.*\.signal\.org',
    ],
    'Discord': [
        r'.*\.discord\.(com|gg)',
    ],
    'Slack': [
        r'.*\.slack\.com',
    ],
    'iMessage': [
        r'.*\.icloud\.com',
        r'.*\.apple\.com/.*message',
    ],
}


def identify_app(host: str) -> Optional[str]:
    """Identify messaging app from hostname."""
    for app_name, patterns in APP_PATTERNS.items():
        for pattern in patterns:
            if re.match(pattern, host, re.IGNORECASE):
                return app_name
    return None


def extract_contact_identifier(flow: http.HTTPFlow, app_name: str) -> Optional[str]:
    """Extract contact identifier from request (phone hash, user ID, etc.)."""
    # This is simplified - real implementation would parse request bodies,
    # URL parameters, and headers based on app-specific protocols
    
    path = flow.request.path
    
    # Common patterns
    phone_hash = re.search(r'/user/([a-f0-9]{32,})', path)
    if phone_hash:
        return phone_hash.group(1)
    
    user_id = re.search(r'/(?:chat|conversation|dm)/([^/\?]+)', path)
    if user_id:
        return user_id.group(1)
    
    return None


def analyze_timing_pattern(flow: http.HTTPFlow) -> str:
    """Analyze request timing to infer activity type."""
    # In a real implementation, this would track request intervals
    # For now, return a placeholder
    return "single"


def extract_device_fingerprint(flow: http.HTTPFlow) -> Dict[str, Any]:
    """Extract device identifying headers."""
    fingerprint = {}
    
    headers_of_interest = [
        'User-Agent',
        'X-Device-ID',
        'X-Client-Version',
        'Accept-Language',
        'X-Platform',
    ]
    
    for header in headers_of_interest:
        value = flow.request.headers.get(header)
        if value:
            fingerprint[header] = value
    
    return fingerprint


def calculate_exposure_level(metadata: Dict[str, Any]) -> str:
    """Calculate metadata exposure level."""
    exposure_score = 0
    
    if metadata.get('contact_identifier'):
        exposure_score += 3
    
    if metadata.get('device_fingerprint') and len(metadata['device_fingerprint']) > 2:
        exposure_score += 2
    
    if metadata.get('message_size', 0) > 0:
        exposure_score += 1
    
    if exposure_score >= 4:
        return "high"
    elif exposure_score >= 2:
        return "moderate"
    else:
        return "minimal"


def analyze_request(flow: http.HTTPFlow) -> Optional[Dict[str, Any]]:
    """Analyze HTTP request and extract metadata if it's from a messaging app."""
    app_name = identify_app(flow.request.host)
    
    if not app_name:
        return None
    
    # Extract metadata
    contact_identifier = extract_contact_identifier(flow, app_name)
    device_fingerprint = extract_device_fingerprint(flow)
    timing_pattern = analyze_timing_pattern(flow)
    
    # Determine if E2E encrypted (simplified - check for known E2E paths)
    is_e2e = '/e2e/' in flow.request.path or 'encrypted' in flow.request.path.lower()
    
    metadata = {
        'app_name': app_name,
        'contact_identifier': contact_identifier,
        'message_size': len(flow.request.content) if flow.request.content else 0,
        'timing_pattern': timing_pattern,
        'device_fingerprint': device_fingerprint,
        'is_e2e_encrypted': is_e2e,
    }
    
    metadata['exposure_level'] = calculate_exposure_level(metadata)
    
    return metadata
