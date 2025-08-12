# Multi-stage Dockerfile for Product Oracle v2
# Supports both development and production deployments with MCP servers

# Stage 1: Base Runtime - Python + Node.js
FROM python:3.13-slim AS base

# Install system dependencies and Node.js
RUN apt-get update && apt-get install -y \
    curl \
    git \
    build-essential \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install UV package manager
RUN pip install --no-cache-dir uv

# Verify installations
RUN python --version && node --version && npm --version && uv --version

# Set working directory
WORKDIR /app

# Create non-root user for security
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app

# Stage 2: Dependencies
FROM base AS dependencies

# Copy dependency files
COPY --chown=appuser:appuser pyproject.toml uv.lock ./

# Install Python dependencies using UV (as root to avoid permission issues)
RUN uv sync --frozen --no-dev

# Pre-cache frequently used MCP servers to reduce cold starts
RUN npm install -g @hubspot/mcp-server \
    && npm cache clean --force

# Create directory for runtime data and ensure proper ownership
RUN mkdir -p /app/.langgraph_api && \
    mkdir -p /app/.venv && \
    chown -R appuser:appuser /app

USER appuser

# Stage 3: Development Image
FROM dependencies AS development

# Copy all application code
COPY --chown=appuser:appuser . .

# Set development environment variables
ENV DEPLOYMENT_ENV=local \
    PYTHONUNBUFFERED=1 \
    LOG_COLOR=true \
    UV_SYSTEM_PYTHON=1

# Expose development server port
EXPOSE 8000

# Volume for persistent data
VOLUME ["/app/.langgraph_api"]

# Development entrypoint - can be overridden
CMD ["uv", "run", "langgraph", "dev", "--host", "0.0.0.0", "--port", "8000"]

# Stage 4: Production Image
FROM dependencies AS production

# Copy only necessary application code (no dev files)
COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser langgraph.json ./
COPY --chown=appuser:appuser CLAUDE.md ./

# Set production environment variables
ENV DEPLOYMENT_ENV=production \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LOG_COLOR=false \
    UV_SYSTEM_PYTHON=1

# Create health check script
RUN echo '#!/bin/sh\ncurl -f http://localhost:8000/health || exit 1' > /app/healthcheck.sh \
    && chmod +x /app/healthcheck.sh

# Expose production server port
EXPOSE 8000

# Volume for persistent data
VOLUME ["/app/.langgraph_api"]

# Add health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["/app/healthcheck.sh"]

# Production entrypoint
CMD ["uv", "run", "langgraph", "deploy", "--host", "0.0.0.0", "--port", "8000"]

# Stage 5: Testing Image
FROM development AS testing

# Install additional testing dependencies
RUN uv pip install pytest pytest-asyncio pytest-cov

# Set testing environment
ENV DEPLOYMENT_ENV=test \
    TESTING=true

# Run tests by default
CMD ["uv", "run", "pytest", "-v"]

# Stage 6: AWS Bedrock Production
FROM production AS aws-production

# Set AWS-specific environment variables
ENV DEPLOYMENT_ENV=aws \
    AWS_REGION=${AWS_REGION:-us-east-1}

# AWS uses IRSA for credentials, no need to copy credentials
# The pod's service account will provide credentials automatically

# Same production entrypoint but with AWS configuration
CMD ["uv", "run", "langgraph", "deploy", "--host", "0.0.0.0", "--port", "8000"]