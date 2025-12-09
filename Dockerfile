FROM python:3.11-slim

WORKDIR /app

# Copy project files
COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
COPY config/ ./config/

# Install the package in development mode
RUN pip install -e .

# Expose the port the app runs on
EXPOSE 8080

# Set default to HTTP mode (more scalable for containerized deployments)
ENV SERVICENOW_SERVER_MODE=http

# Command to run the application - defaults to HTTP, can switch to SSE
CMD if [ "$SERVICENOW_SERVER_MODE" = "sse" ]; then \
        servicenow-mcp-sse --host=0.0.0.0 --port=8080; \
    else \
        servicenow-mcp-http --host=0.0.0.0 --port=8080; \
    fi
