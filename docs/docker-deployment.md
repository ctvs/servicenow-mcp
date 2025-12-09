# Docker Deployment Guide

This guide covers deploying the ServiceNow MCP server using Docker for scalable, production-ready deployments.

## Quick Start

### 1. HTTP Server (Recommended for Production)

```bash
# Build and run HTTP server
docker-compose up servicenow-mcp-http

# Or run in background
docker-compose up -d servicenow-mcp-http
```

The HTTP server will be available at `http://localhost:8080`

### 2. SSE Server (Alternative)

```bash
# Run SSE server
docker-compose --profile sse up servicenow-mcp-sse
```

The SSE server will be available at `http://localhost:8081`

## Configuration

### Environment Variables

You can configure the server using environment variables in several ways:

#### Option 1: Docker Compose Environment

Edit `docker-compose.yml`:

```yaml
environment:
  - SERVICENOW_SERVER_MODE=http
  - SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
  - SERVICENOW_USERNAME=your-username
  - SERVICENOW_PASSWORD=your-password
  - MCP_TOOL_PACKAGE=catalog_builder  # Optional: restrict tools
```

#### Option 2: Environment File

Create a `.env` file:

```bash
SERVICENOW_SERVER_MODE=http
SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
SERVICENOW_USERNAME=your-username
SERVICENOW_PASSWORD=your-password
MCP_TOOL_PACKAGE=full
```

Then run:

```bash
docker-compose --env-file .env up
```

#### Option 3: Runtime Headers (HTTP Mode Only)

The HTTP server supports dynamic configuration via headers:

```bash
curl -X POST http://localhost:8080/call_tool \
  -H "X-ServiceNow-Instance: dev12345" \
  -H "X-ServiceNow-Username: admin" \
  -H "X-ServiceNow-Password: password" \
  -H "X-ServiceNow-Tool-Package: service_desk" \
  -d '{"name": "list_incidents", "arguments": {}}'
```

## Scaling

### Horizontal Scaling

Run multiple HTTP server instances:

```bash
# Scale to 3 instances
docker-compose up --scale servicenow-mcp-http=3
```

**Note:** You'll need to configure a load balancer (nginx, HAProxy, etc.) to distribute traffic across instances.

### Docker Swarm

For production clustering:

```bash
# Initialize swarm
docker swarm init

# Deploy as a stack
docker stack deploy -c docker-compose.yml servicenow-mcp

# Scale the service
docker service scale servicenow-mcp_servicenow-mcp-http=5
```

## Production Deployment

### 1. Build Production Image

```bash
# Build optimized image
docker build -t servicenow-mcp:latest .

# Tag for registry
docker tag servicenow-mcp:latest your-registry.com/servicenow-mcp:v1.0.0

# Push to registry
docker push your-registry.com/servicenow-mcp:v1.0.0
```

### 2. Production Docker Compose

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'

services:
  servicenow-mcp-http:
    image: your-registry.com/servicenow-mcp:v1.0.0
    ports:
      - "8080:8080"
    environment:
      - SERVICENOW_SERVER_MODE=http
    restart: always
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
        reservations:
          cpus: '0.25'
          memory: 256M
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

### 3. Security Considerations

#### Use Secrets for Credentials

```yaml
services:
  servicenow-mcp-http:
    # ... other config
    secrets:
      - servicenow_username
      - servicenow_password
    environment:
      - SERVICENOW_USERNAME_FILE=/run/secrets/servicenow_username
      - SERVICENOW_PASSWORD_FILE=/run/secrets/servicenow_password

secrets:
  servicenow_username:
    external: true
  servicenow_password:
    external: true
```

#### Network Security

```yaml
networks:
  servicenow-internal:
    driver: overlay
    encrypted: true
    attachable: false
```

## Monitoring

### Health Checks

The HTTP server includes built-in health checks:

```bash
# Check health
curl http://localhost:8080/health

# Expected response: {"status": "healthy"}
```

### Logs

```bash
# View logs
docker-compose logs -f servicenow-mcp-http

# View logs for specific container
docker logs <container_id>
```

### Metrics

For production monitoring, consider adding:

- Prometheus metrics endpoint
- Grafana dashboards
- Log aggregation (ELK stack)
- APM tools (New Relic, DataDog)

## Troubleshooting

### Common Issues

#### 1. Container Won't Start

```bash
# Check logs
docker-compose logs servicenow-mcp-http

# Check container status
docker-compose ps
```

#### 2. Health Check Failures

```bash
# Test health endpoint manually
curl -v http://localhost:8080/health

# Check if curl is available in container
docker-compose exec servicenow-mcp-http curl --version
```

#### 3. ServiceNow Connection Issues

```bash
# Test connection from container
docker-compose exec servicenow-mcp-http \
  curl -u username:password \
  https://your-instance.service-now.com/api/now/table/sys_properties?sysparm_limit=1
```

### Performance Tuning

#### Memory Optimization

```yaml
environment:
  - PYTHONOPTIMIZE=1
  - PYTHONUNBUFFERED=1
deploy:
  resources:
    limits:
      memory: 256M
```

#### CPU Optimization

```yaml
deploy:
  resources:
    limits:
      cpus: '0.5'
```

## Tool Package Configuration

Restrict available tools per deployment:

```yaml
environment:
  - MCP_TOOL_PACKAGE=service_desk  # Only incident management tools
```

Available packages:
- `service_desk`: Incident management + basic lookup
- `catalog_builder`: Service catalog management
- `change_coordinator`: Change request lifecycle
- `knowledge_author`: Knowledge base management
- `platform_developer`: Script includes + workflows
- `system_administrator`: User/group management
- `agile_management`: Stories, epics, tasks
- `full`: All tools (default)
- `none`: No tools

## Examples

### Multi-Tenant Deployment

```yaml
services:
  # Customer A - Service Desk
  customer-a-servicedesk:
    build: .
    ports:
      - "8080:8080"
    environment:
      - SERVICENOW_SERVER_MODE=http
      - MCP_TOOL_PACKAGE=service_desk

  # Customer B - Catalog Management
  customer-b-catalog:
    build: .
    ports:
      - "8081:8080"
    environment:
      - SERVICENOW_SERVER_MODE=http
      - MCP_TOOL_PACKAGE=catalog_builder
```

### Development vs Production

```bash
# Development
docker-compose -f docker-compose.yml up

# Production
docker-compose -f docker-compose.prod.yml up
```

## Next Steps

- Set up monitoring and alerting
- Configure log aggregation
- Implement CI/CD pipeline
- Set up backup and disaster recovery
- Configure SSL/TLS termination
- Implement rate limiting
