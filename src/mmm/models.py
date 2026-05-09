"""SQLAlchemy models for metadata storage."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, JSON, Boolean
from .database import Base


class MetadataCapture(Base):
    """Captured metadata from messaging app traffic."""
    
    __tablename__ = "metadata_captures"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    app_name = Column(String(50), index=True)  # WhatsApp, Telegram, Signal, etc.
    
    # Connection metadata
    source_ip = Column(String(45))
    destination_ip = Column(String(45))
    destination_domain = Column(String(255))
    
    # Request metadata
    request_method = Column(String(10))
    request_path = Column(String(500))
    user_agent = Column(String(500))
    
    # Extracted metadata (what the app is leaking)
    contact_identifier = Column(String(255))  # Phone number hash, user ID, etc.
    message_size = Column(Integer)  # Size can reveal message type
    timing_pattern = Column(String(50))  # "burst", "single", "sequential"
    device_fingerprint = Column(JSON)  # Headers that identify device
    
    # Analysis flags
    is_e2e_encrypted = Column(Boolean, default=False)
    metadata_exposure_level = Column(String(20))  # "minimal", "moderate", "high"
    headers = Column(JSON)  # Full headers for detailed analysis
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "app_name": self.app_name,
            "source_ip": self.source_ip,
            "destination": self.destination_domain,
            "contact": self.contact_identifier,
            "message_size": self.message_size,
            "exposure_level": self.metadata_exposure_level,
            "is_encrypted": self.is_e2e_encrypted,
        }
