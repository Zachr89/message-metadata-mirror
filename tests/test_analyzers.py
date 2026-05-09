"""Tests for request analyzers."""

import pytest
from mitmproxy.test import tflow
from mmm.analyzers import identify_app, analyze_request


def test_identify_whatsapp():
    """Test WhatsApp domain identification."""
    assert identify_app("web.whatsapp.com") == "WhatsApp"
    assert identify_app("v.whatsapp.net") == "WhatsApp"


def test_identify_telegram():
    """Test Telegram domain identification."""
    assert identify_app("api.telegram.org") == "Telegram"
    assert identify_app("web.telegram.org") == "Telegram"


def test_identify_signal():
    """Test Signal domain identification."""
    assert identify_app("chat.signal.org") == "Signal"


def test_unknown_domain():
    """Test unknown domain returns None."""
    assert identify_app("example.com") is None


def test_analyze_request():
    """Test full request analysis."""
    flow = tflow.tflow()
    flow.request.host = "web.whatsapp.com"
    flow.request.path = "/chat/user/abc123def456"
    flow.request.headers["User-Agent"] = "WhatsApp/2.0"
    
    metadata = analyze_request(flow)
    
    assert metadata is not None
    assert metadata['app_name'] == "WhatsApp"
    assert metadata['contact_identifier'] is not None
    assert 'exposure_level' in metadata
