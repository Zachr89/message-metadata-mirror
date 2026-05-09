"""mitmproxy-based traffic capture and analysis."""

import asyncio
import os
from typing import Optional
from mitmproxy import http, options
from mitmproxy.tools.dump import DumperMaster
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from datetime import datetime

from .models import MetadataCapture
from .analyzers import analyze_request


class MetadataAddon:
    """mitmproxy addon that captures messaging app metadata."""
    
    def __init__(self, db_url: str):
        self.db_url = db_url
        self.engine = None
        self.session_maker = None
        
    async def _init_db(self):
        """Initialize database connection for addon."""
        if not self.engine:
            self.engine = create_async_engine(self.db_url)
            self.session_maker = async_sessionmaker(self.engine, expire_on_commit=False)
    
    async def request(self, flow: http.HTTPFlow) -> None:
        """Capture and analyze HTTP requests."""
        await self._init_db()
        
        # Analyze the request to extract metadata
        metadata = analyze_request(flow)
        
        if metadata:  # Only store if we identified a messaging app
            async with self.session_maker() as session:
                capture = MetadataCapture(
                    timestamp=datetime.utcnow(),
                    app_name=metadata['app_name'],
                    source_ip=flow.client_conn.peername[0] if flow.client_conn.peername else None,
                    destination_ip=flow.server_conn.address[0] if flow.server_conn.address else None,
                    destination_domain=flow.request.host,
                    request_method=flow.request.method,
                    request_path=flow.request.path,
                    user_agent=flow.request.headers.get('User-Agent', ''),
                    contact_identifier=metadata.get('contact_identifier'),
                    message_size=metadata.get('message_size'),
                    timing_pattern=metadata.get('timing_pattern'),
                    device_fingerprint=metadata.get('device_fingerprint'),
                    is_e2e_encrypted=metadata.get('is_e2e_encrypted', False),
                    metadata_exposure_level=metadata.get('exposure_level', 'unknown'),
                    headers=dict(flow.request.headers),
                )
                session.add(capture)
                await session.commit()


class ProxyManager:
    """Manages the mitmproxy instance."""
    
    def __init__(self):
        self.master: Optional[DumperMaster] = None
        self.privacy_mode = False
        self.db_url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./metadata_mirror.db")
        
    async def start(self):
        """Start the proxy server."""
        proxy_port = int(os.getenv("PROXY_PORT", "8080"))
        
        opts = options.Options(
            listen_host='0.0.0.0',
            listen_port=proxy_port,
            ssl_insecure=True,  # Allow self-signed certs for analysis
        )
        
        self.master = DumperMaster(opts)
        self.master.addons.add(MetadataAddon(self.db_url))
        
        # Run proxy in background
        asyncio.create_task(self._run_proxy())
        
    async def _run_proxy(self):
        """Run the proxy server."""
        try:
            await self.master.run()
        except Exception as e:
            print(f"Proxy error: {e}")
    
    async def stop(self):
        """Stop the proxy server."""
        if self.master:
            self.master.shutdown()
    
    async def toggle_privacy_mode(self) -> bool:
        """Toggle privacy-enhanced routing."""
        self.privacy_mode = not self.privacy_mode
        # In a full implementation, this would configure upstream proxies/Tor
        return self.privacy_mode
