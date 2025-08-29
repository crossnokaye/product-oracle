# ===============================================================================================
# DOCKERFILE FOR PRODUCT ORACLE V2 - KUBERO OPTIMIZED
# ===============================================================================================
# This Dockerfile builds the Product Oracle v2 LangGraph application for deployment on Kubero
# - Uses UV package manager for Python dependencies
# - Supports both GitHub token (Kubero CI/CD) and SSH key authentication (local development)
# - Runs LangGraph server on port 8080 as required by Kubero
#
# HOW TO BUILD THIS IMAGE:
# ------------------------
# Option 1 - Kubero Deployment (automatic):
#   GITHUB_TOKEN is automatically passed as a build arg by Kubero
#
# Option 2 - Local Development with SSH Keys (if you add private deps later):
#   docker build --ssh default -t product-oracle .
#
# Option 3 - Local Development with Token (if you add private deps later):
#   docker build --build-arg GITHUB_TOKEN=ghp_your_token_here -t product-oracle .
#
# HOW TO RUN LOCALLY:
#   docker run -p 8080:8080 \
#     -e ANTHROPIC_API_KEY="your-key" \
#     -e LANGCHAIN_API_KEY="your-key" \
#     -e LANGCHAIN_TRACING_V2="true" \
#     -e LANGCHAIN_PROJECT="product-oracle-v2" \
#     -e TAVILY_API_KEY="your-key" \
#     -e HUBSPOT_PRIVATE_APP_ACCESS_TOKEN="your-key" \
#     -e SLACK_MCP_XOXP_TOKEN="your-key" \
#     product-oracle
# ===============================================================================================

FROM python:3.13-slim-bookworm

# ===============================================================================================
# STEP 1: INSTALL SYSTEM DEPENDENCIES
# ===============================================================================================
# We need:
# - curl: to download the uv installer and for health checks
# - ca-certificates: for HTTPS connections
# - git: to clone repositories (future private deps)
# - openssh-client: for SSH-based git operations
# - build-essential: for compiling Python packages with C extensions
# - Node.js: for MCP servers (HubSpot, Slack, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    git \
    openssh-client \
    build-essential \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /root/.ssh \
    && ssh-keyscan github.com >> /root/.ssh/known_hosts

# Install Node.js 20.x for MCP servers
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ===============================================================================================
# STEP 2: INSTALL UV PACKAGE MANAGER
# ===============================================================================================
# UV is a fast Python package manager written in Rust (https://github.com/astral-sh/uv)
ADD https://astral.sh/uv/install.sh /uv-installer.sh
RUN sh /uv-installer.sh && rm /uv-installer.sh
ENV PATH="/root/.local/bin/:$PATH"

# Set working directory for the application
WORKDIR /app

# ===============================================================================================
# STEP 3: CONFIGURE GIT FOR PRIVATE REPOSITORY ACCESS (FUTURE-PROOFING)
# ===============================================================================================
# This handles authentication for private GitHub repositories if you add them later:
# - With GITHUB_TOKEN (Kubero): Rewrites all GitHub URLs to use HTTPS with the token
# - Without GITHUB_TOKEN (local): Will be handled per-command with SSH mount
ARG GITHUB_TOKEN
RUN if [ -n "$GITHUB_TOKEN" ]; then \
      echo "Configuring git to use GITHUB_TOKEN for authentication..." && \
      git config --global url."https://${GITHUB_TOKEN}@github.com/".insteadOf "https://github.com/"; \
    else \
      echo "No GITHUB_TOKEN found, will use SSH authentication if needed"; \
    fi

# ===============================================================================================
# STEP 4: COPY DEPENDENCY FILES (LAYER CACHING OPTIMIZATION)
# ===============================================================================================
# We copy only the dependency files first for better Docker layer caching
COPY pyproject.toml uv.lock ./

# ===============================================================================================
# STEP 5: INSTALL PYTHON DEPENDENCIES
# ===============================================================================================
# The --mount=type=ssh forwards your SSH agent for local development (if private deps added)
# If no GITHUB_TOKEN, we temporarily rewrite HTTPS to SSH for this command
ARG GITHUB_TOKEN
RUN --mount=type=ssh \
    if [ -z "$GITHUB_TOKEN" ]; then \
      git config --global url."ssh://git@github.com/".insteadOf "https://github.com/"; \
    fi && \
    uv sync --frozen --no-dev --no-install-project

# ===============================================================================================
# STEP 6: INSTALL MCP SERVERS (OPTIONAL BUT RECOMMENDED)
# ===============================================================================================
# Pre-cache frequently used MCP servers to reduce cold starts
# Comment out if you don't need these or want faster builds
RUN npm install -g @hubspot/mcp-server 2>/dev/null || echo "HubSpot MCP server not available yet" && \
    npm cache clean --force

# ===============================================================================================
# STEP 7: COPY APPLICATION CODE
# ===============================================================================================
# Copy the application code after dependencies for better caching
COPY src/ ./src/
COPY langgraph.json ./
COPY CLAUDE.md ./

# ===============================================================================================
# STEP 8: INSTALL THE LOCAL PACKAGE
# ===============================================================================================
# Install the application package itself
RUN uv sync --frozen --no-dev

# ===============================================================================================
# STEP 9: CREATE DIRECTORIES AND SET PERMISSIONS
# ===============================================================================================
# Create necessary directories for LangGraph
RUN mkdir -p /app/.langgraph_api && \
    mkdir -p /tmp/.langgraph && \
    chmod -R 777 /tmp/.langgraph

# ===============================================================================================
# STEP 10: CONFIGURE RUNTIME ENVIRONMENT
# ===============================================================================================
# Expose port 8080 as required by Kubero (not 8000)
EXPOSE 8080

# Activate the virtual environment by adding it to PATH
ENV PATH="/app/.venv/bin:$PATH"

# Add the app directory to Python path
ENV PYTHONPATH="/app:${PYTHONPATH:-}"

# Set Python environment variables for production
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Set deployment environment - will be overridden by Kubero with actual value
ENV DEPLOYMENT_ENV=production

# Set HOME to /tmp for writable directory in read-only containers
ENV HOME=/tmp

# LangGraph specific environment
ENV LANGGRAPH_HOST=0.0.0.0 \
    LANGGRAPH_PORT=8080

# ===============================================================================================
# STEP 11: CREATE HEALTH CHECK ENDPOINT WRAPPER
# ===============================================================================================
# Create a simple health check script that LangGraph can use
RUN echo '#!/bin/sh\ncurl -f http://localhost:8080/health || curl -f http://localhost:8080/ || exit 1' > /app/healthcheck.sh \
    && chmod +x /app/healthcheck.sh

# Add Docker health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["/app/healthcheck.sh"]

# ===============================================================================================
# STEP 12: SET THE STARTUP COMMAND
# ===============================================================================================
# Run LangGraph server on port 8080 (Kubero requirement)
# Using 'dev' mode as it's more flexible and includes built-in server
# The environment variables from Kubero will be automatically passed through
CMD ["langgraph", "dev", "--host", "0.0.0.0", "--port", "8080"]

# ===============================================================================================
# ENVIRONMENT VARIABLES REQUIRED AT RUNTIME (set in Kubero):
# ===============================================================================================
# Core LLM Configuration:
#   DEPLOYMENT_ENV=aws                    # For AWS Bedrock mode (optional)
#   AWS_REGION=us-east-1                  # When using AWS Bedrock
#   ANTHROPIC_API_KEY=sk-...              # For direct Anthropic API (local mode)
#   OPENAI_API_KEY=sk-...                 # Alternative LLM (optional)
#
# LangChain/LangSmith Configuration:
#   LANGCHAIN_API_KEY=ls-...              # LangSmith tracing
#   LANGCHAIN_TRACING_V2=true             # Enable tracing
#   LANGCHAIN_PROJECT=product-oracle-v2   # Project name in LangSmith
#
# External Service APIs:
#   TAVILY_API_KEY=tvly-...               # Web search capability
#   HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=...  # HubSpot CRM access
#   SLACK_MCP_XOXP_TOKEN=xoxp-...        # Slack workspace access
# ===============================================================================================