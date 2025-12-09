"""
HTTP middleware utilities for ServiceNow MCP server.
"""

from contextvars import ContextVar
from typing import Dict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

# Context variable to store HTTP headers for the current request
request_headers: ContextVar[Dict[str, str]] = ContextVar('request_headers', default={})


class HeaderExtractionMiddleware(BaseHTTPMiddleware):
    """Middleware to extract HTTP headers and store them in context variable."""
    
    async def dispatch(self, request: Request, call_next):
        """Extract headers and store in context variable."""
        # Extract all headers as a dictionary
        headers = dict(request.headers)
        
        # Store headers in context variable
        token = request_headers.set(headers)
        
        try:
            # Process the request
            response = await call_next(request)
            return response
        finally:
            # Clean up context
            request_headers.reset(token)


def get_request_headers() -> Dict[str, str]:
    """Get headers from the current request context."""
    try:
        return request_headers.get()
    except LookupError:
        return {}
