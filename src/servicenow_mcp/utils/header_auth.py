"""
Header-based authentication utilities for ServiceNow MCP server.
"""

import logging
import os
from typing import Dict, Optional

from servicenow_mcp.auth.auth_manager import AuthManager
from servicenow_mcp.utils.config import AuthConfig, AuthType, BasicAuthConfig, ServerConfig

logger = logging.getLogger(__name__)


def create_servicenow_config_from_headers(headers: Dict[str, str]) -> Optional[ServerConfig]:
    """
    Create ServiceNow configuration from HTTP headers.
    
    Supported headers for ServiceNow credentials:
    - X-ServiceNow-Instance: ServiceNow instance URL or name
    - X-ServiceNow-Username: ServiceNow username
    - X-ServiceNow-Password: ServiceNow password
    - X-ServiceNow-Token: OAuth token (alternative to username/password)
    
    Args:
        headers: HTTP headers dictionary
        
    Returns:
        ServerConfig if valid ServiceNow credentials found, None otherwise
    """
    # Normalize header names to lowercase for case-insensitive lookup
    normalized_headers = {k.lower(): v for k, v in headers.items()}
    
    # Check headers first, then environment variables as fallback
    instance = (
        normalized_headers.get('x-servicenow-instance') or 
        os.getenv('SERVICENOW_INSTANCE') or
        os.getenv('SERVICENOW_INSTANCE_URL')
    )
    username = (
        normalized_headers.get('x-servicenow-username') or 
        os.getenv('SERVICENOW_USERNAME')
    )
    password = (
        normalized_headers.get('x-servicenow-password') or 
        os.getenv('SERVICENOW_PASSWORD')
    )
    token = normalized_headers.get('x-servicenow-token')
    
    if not instance:
        logger.debug("No ServiceNow instance found in headers or environment")
        return None
        
    # Construct instance URL if only instance name provided
    if not instance.startswith('http'):
        instance_url = f"https://{instance}.service-now.com"
    else:
        instance_url = instance
        
    # Create auth config based on available credentials
    if token:
        # OAuth token authentication
        auth_config = AuthConfig(
            type=AuthType.API_KEY,
            api_key={
                "header_name": "Authorization",
                "api_key": f"Bearer {token}"
            }
        )
    elif username and password:
        # Basic authentication
        auth_config = AuthConfig(
            type=AuthType.BASIC,
            basic=BasicAuthConfig(username=username, password=password)
        )
    else:
        logger.debug("No valid ServiceNow credentials found")
        return None
        
    return ServerConfig(instance_url=instance_url, auth=auth_config)


def get_tool_package_from_headers(headers: Dict[str, str]) -> str:
    """
    Get tool package from HTTP headers or environment variables.
    
    Supported headers:
    - X-ServiceNow-Tool-Package: Tool package name (e.g., 'catalog_builder', 'service_desk')
    
    Args:
        headers: HTTP headers dictionary
        
    Returns:
        Tool package name, defaults to environment variable or 'full'
    """
    # Normalize header names to lowercase for case-insensitive lookup
    normalized_headers = {k.lower(): v for k, v in headers.items()}
    
    # Check headers first, then environment variables as fallback
    tool_package = (
        normalized_headers.get('x-servicenow-tool-package') or 
        os.getenv('MCP_TOOL_PACKAGE', 'full')
    )
    
    logger.debug(f"Tool package determined: {tool_package}")
    return tool_package


def get_servicenow_config_from_headers(headers: Dict[str, str]) -> tuple[ServerConfig, AuthManager, str]:
    """
    Get ServiceNow configuration and tool package from headers.
    
    Args:
        headers: HTTP headers dictionary
    
    Returns:
        Tuple of (ServerConfig, AuthManager, tool_package) for ServiceNow connection
        
    Raises:
        ValueError: If no valid ServiceNow credentials are found
    """
    config = create_servicenow_config_from_headers(headers)
    tool_package = get_tool_package_from_headers(headers)
    
    if config:
        auth_manager = AuthManager(config.auth, config.instance_url)
        logger.info(f"Using ServiceNow credentials for instance: {config.instance_url}")
        return config, auth_manager, tool_package
    else:
        logger.error("No ServiceNow credentials provided in headers or environment variables")
        raise ValueError("ServiceNow credentials required via HTTP headers: X-ServiceNow-Instance, X-ServiceNow-Username, X-ServiceNow-Password")
