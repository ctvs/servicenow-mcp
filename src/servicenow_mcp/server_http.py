"""
ServiceNow MCP Server with HTTP Stream Transport

This module provides an HTTP streaming implementation of the ServiceNow MCP server
that accepts ServiceNow credentials via HTTP headers for multi-tenant scenarios.
"""

import argparse
import logging

import uvicorn
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.middleware.cors import CORSMiddleware

from servicenow_mcp.server import ServiceNowMCP
from servicenow_mcp.utils.config import AuthConfig, AuthType, BasicAuthConfig, ServerConfig
from servicenow_mcp.utils.header_auth import get_servicenow_config_from_headers
from servicenow_mcp.utils.http_middleware import HeaderExtractionMiddleware, get_request_headers

logger = logging.getLogger(__name__)


class ServiceNowHTTPServer:
    """
    ServiceNow MCP Server with HTTP streaming transport.
    
    This server has NO authentication - it's an open HTTP endpoint.
    It accepts ServiceNow credentials via HTTP headers to connect to
    different ServiceNow instances (multi-tenant support).
    """

    def __init__(self):
        """
        Initialize the HTTP ServiceNow MCP server.
        
        This server is purely header-based - no default ServiceNow configuration.
        ServiceNow credentials must be provided via HTTP headers for each request.
        """
        # Initialize FastMCP server for HTTP streaming (no MCP auth)
        # Configure for Docker deployment with proper host handling
        self.server = FastMCP(
            "ServiceNow MCP Server",
            stateless_http=True,
            json_response=True
        )
        
        # Create a minimal placeholder config just for tool definitions
        # This won't be used for actual ServiceNow connections
        placeholder_config = ServerConfig(
            instance_url="https://placeholder.service-now.com",
            auth=AuthConfig(
                type=AuthType.BASIC,
                basic=BasicAuthConfig(username="placeholder", password="placeholder")
            )
        )
        
        # Initialize the base ServiceNow MCP for tool definitions only
        self.base_mcp = ServiceNowMCP(placeholder_config)
        
        # Register tools with FastMCP
        self._register_tools()

    def _register_tools(self):
        """Register all ServiceNow tools with the HTTP server."""
        logger.info("Registering ServiceNow tools with HTTP server...")
        
        # Get tool definitions from base MCP
        for tool_name, definition in self.base_mcp.tool_definitions.items():
            if tool_name in self.base_mcp.enabled_tool_names:
                impl_func, params_model, _return_annotation, description, _serialization = definition
                
                # Create a wrapper function that handles ServiceNow credentials and tool filtering from headers
                def create_tool_wrapper(tool_name, impl_func, params_model):
                    def tool_wrapper(**kwargs):
                        # Extract headers from context variable
                        headers = get_request_headers()
                        logger.info(f"Tool '{tool_name}' called with headers: {list(headers.keys())}")
                        
                        # Get ServiceNow credentials and tool package from headers
                        config, auth_manager, tool_package = get_servicenow_config_from_headers(headers)
                        
                        # Check if tool is allowed in the requested package
                        if not self._is_tool_allowed(tool_name, tool_package):
                            logger.warning(f"Tool '{tool_name}' not allowed in package '{tool_package}'")
                            return {"error": f"Tool '{tool_name}' is not available in package '{tool_package}'"}
                        
                        # Parse parameters using the Pydantic model
                        try:
                            params = params_model(**kwargs)
                        except Exception as e:
                            logger.error(f"Invalid arguments for tool '{tool_name}': {e}")
                            return {"error": f"Invalid arguments: {e}"}
                        
                        # Execute the tool with ServiceNow credentials
                        try:
                            result = impl_func(config, auth_manager, params)
                            logger.info(f"Successfully executed tool '{tool_name}' for instance: {config.instance_url} (package: {tool_package})")
                            return result
                        except Exception as e:
                            logger.error(f"Error executing tool '{tool_name}': {e}")
                            return {"error": f"Tool execution failed: {e}"}
                    
                    return tool_wrapper
                
                # Register the tool with FastMCP
                tool_wrapper = create_tool_wrapper(tool_name, impl_func, params_model)
                
                # Add the tool to FastMCP using the @tool decorator approach
                try:
                    # Use the FastMCP @tool decorator to register the tool
                    decorated_tool = self.server.tool(name=tool_name, description=description)(tool_wrapper)
                    logger.debug(f"Registered tool: {tool_name}")
                except Exception as e:
                    logger.error(f"Failed to register tool '{tool_name}': {e}")

        logger.info(f"Registered {len(self.base_mcp.enabled_tool_names)} tools with HTTP server (dynamic filtering enabled)")

    def _is_tool_allowed(self, tool_name: str, tool_package: str) -> bool:
        """
        Check if a tool is allowed in the specified package.
        
        Args:
            tool_name: Name of the tool to check
            tool_package: Package name to check against
            
        Returns:
            True if tool is allowed, False otherwise
        """
        # Always allow introspection tool (except in 'none' package)
        if tool_name == "list_tool_packages":
            return tool_package != "none"
        
        # Check if package exists
        if tool_package not in self.base_mcp.package_definitions:
            logger.warning(f"Unknown tool package '{tool_package}', defaulting to 'none'")
            tool_package = "none"
        
        # Get allowed tools for the package
        allowed_tools = self.base_mcp.package_definitions.get(tool_package, [])
        
        return tool_name in allowed_tools

    def start(self, host: str = "0.0.0.0", port: int = 8080):
        """
        Start the HTTP streaming MCP server.
        
        The server itself has NO authentication - it's an open HTTP endpoint.
        ServiceNow credentials are provided via HTTP headers.

        Args:
            host: Host address to bind to
            port: Port to listen on
        """
        logger.info(f"Starting ServiceNow HTTP MCP server on {host}:{port}")
        logger.info("🔓 MCP Server Authentication: NONE (open HTTP endpoint)")
        logger.info("🔑 ServiceNow Authentication: Via HTTP headers")
        logger.info("🔧 Tool Package Filtering: Via HTTP headers (dynamic per request)")
        logger.info("📡 Supported HTTP headers:")
        logger.info("  • X-ServiceNow-Instance: ServiceNow instance name or URL")
        logger.info("  • X-ServiceNow-Username: ServiceNow username")
        logger.info("  • X-ServiceNow-Password: ServiceNow password")
        logger.info("  • X-ServiceNow-Token: OAuth token (alternative to username/password)")
        logger.info("  • X-ServiceNow-Tool-Package: Tool package name (e.g., 'catalog_builder', 'service_desk')")
        
        # Log available packages
        available_packages = list(self.base_mcp.package_definitions.keys())
        logger.info(f"📦 Available tool packages: {', '.join(available_packages)}")
        
        # Start FastMCP server with streamable-http transport using uvicorn
        # Use ASGI app approach to control host and port
        try:
            # Create ASGI app for streamable-http transport
            app = self.server.streamable_http_app()
            
            # Add header extraction middleware to capture ServiceNow credentials
            app.add_middleware(HeaderExtractionMiddleware)
            
            # Add CORS middleware for browser-based clients like MCP Inspector
            from starlette.middleware.cors import CORSMiddleware
            app = CORSMiddleware(
                app,
                allow_origins=["*"],  # Configure appropriately for production
                allow_methods=["GET", "POST", "DELETE", "OPTIONS"],  # MCP streamable HTTP methods
                allow_headers=["*"],
                expose_headers=["Mcp-Session-Id"],  # Required for MCP clients
            )
            
            # Run with uvicorn to control host and port
            uvicorn.run(app, host=host, port=port)
        except KeyboardInterrupt:
            logger.info("Server stopped by user")
        except Exception as e:
            logger.error(f"Server error: {e}")
            raise


def create_servicenow_http_server() -> ServiceNowHTTPServer:
    """
    Create a ServiceNow HTTP MCP server.
    
    This server is purely header-based - ServiceNow credentials must be provided
    via HTTP headers for each request.

    Returns:
        A configured ServiceNowHTTPServer instance

    Example:
        ```python
        from servicenow_mcp.server_http import create_servicenow_http_server

        # Create header-only ServiceNow MCP server
        server = create_servicenow_http_server()

        # Start the server (no MCP authentication required)
        server.start(host="0.0.0.0", port=8080)
        
        # Clients must provide ServiceNow credentials via headers:
        # X-ServiceNow-Instance: your-instance
        # X-ServiceNow-Username: your-username  
        # X-ServiceNow-Password: your-password
        # X-ServiceNow-Tool-Package: catalog_builder (optional)
        ```
    """
    return ServiceNowHTTPServer()


def main():
    """Main entry point for the HTTP streaming server."""
    load_dotenv()

    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run ServiceNow HTTP MCP server (header-based auth)")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on")
    args = parser.parse_args()

    # Create header-only ServiceNow MCP server
    logger.info("Starting HTTP server with header-based ServiceNow authentication")
    server = create_servicenow_http_server()

    # Start the server (no MCP authentication)
    server.start(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
