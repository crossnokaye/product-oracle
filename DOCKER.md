# Docker Setup for Product Oracle v2

This project includes a comprehensive Docker setup with multi-stage builds for development, production, and testing environments.

## Quick Start

### Prerequisites
- Docker Desktop or Docker Engine
- Python 3.13+ with UV package manager
- Node.js (will be installed in container)

### Setup
1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Fill in your API keys in `.env`

3. Build the development image:
   ```bash
   uv run python scripts/docker_commands.py docker-build-dev
   ```

4. Run the development container:
   ```bash
   uv run python scripts/docker_commands.py docker-run-dev
   ```

5. Access LangGraph Studio at http://localhost:8000

## Available Commands

All Docker commands are available through the Python scripts:

```bash
# Build commands
uv run python scripts/docker_commands.py docker-build-dev    # Build development image
uv run python scripts/docker_commands.py docker-build-prod   # Build production image
uv run python scripts/docker_commands.py docker-build-test   # Build testing image

# Run commands
uv run python scripts/docker_commands.py docker-run-dev      # Run dev server (interactive)
uv run python scripts/docker_commands.py docker-run-prod     # Run production server (background)
uv run python scripts/docker_commands.py docker-test         # Run tests in container

# Utility commands
uv run python scripts/docker_commands.py docker-shell        # Open shell in container
uv run python scripts/docker_commands.py docker-logs         # View container logs
uv run python scripts/docker_commands.py docker-clean        # Clean up all Docker resources

# Docker Compose commands
uv run python scripts/docker_commands.py docker-compose-up   # Start all services
uv run python scripts/docker_commands.py docker-compose-down # Stop all services
```

## Docker Compose

For a complete development environment with optional PostgreSQL and Redis:

```bash
# Start development server only
docker compose up product-oracle-dev

# Start with PostgreSQL
docker compose --profile with-postgres up

# Start with Redis
docker compose --profile with-redis up

# Run tests
docker compose --profile testing up product-oracle-test
```

## Multi-Stage Build Details

The Dockerfile includes multiple stages optimized for different use cases:

### Stages

1. **base**: Python 3.13 + Node.js 20 + system dependencies
2. **dependencies**: Python packages + pre-cached MCP servers
3. **development**: Full source code with hot reload support
4. **production**: Optimized production build
5. **testing**: Test runner with coverage tools
6. **aws-production**: AWS Bedrock-optimized variant

### MCP Server Support

The Docker setup includes:
- Pre-cached `@hubspot/mcp-server` to reduce cold starts
- Dynamic MCP server installation via `npx` for flexibility
- Proper Node.js environment for MCP server execution

### Volume Mounts

- `.langgraph_api/`: Persistent data storage for checkpoints and state
- `.env`: Environment variables (development mode)
- Source code: Mounted for hot reload in development

## Environment Variables

Required variables (see `.env.example`):
- `ANTHROPIC_API_KEY`: For Claude LLM
- `HUBSPOT_PRIVATE_APP_ACCESS_TOKEN`: For HubSpot MCP server
- `LANGCHAIN_API_KEY`: For LangSmith tracing (optional)

AWS Deployment:
- `DEPLOYMENT_ENV=aws`: Triggers AWS Bedrock mode
- `AWS_REGION`: Your AWS region (uses IRSA for credentials)

## Troubleshooting

### Permission Issues
The container runs as non-root user `appuser` (UID 1000). Ensure local files have appropriate permissions.

### MCP Server Connection
First run may be slower as MCP servers are downloaded. Subsequent runs use cached versions.

### Memory Usage
LangGraph uses in-memory processing. Ensure Docker has sufficient memory allocated (4GB+ recommended).

## Production Deployment

For production AWS ECS/Fargate deployment:

1. Build the AWS production image:
   ```bash
   docker build --target aws-production -t product-oracle:aws-prod .
   ```

2. Push to ECR:
   ```bash
   aws ecr get-login-password | docker login --username AWS --password-stdin $ECR_REPO
   docker tag product-oracle:aws-prod $ECR_REPO/product-oracle:latest
   docker push $ECR_REPO/product-oracle:latest
   ```

3. Deploy with IRSA for secure credential management (no API keys in environment)