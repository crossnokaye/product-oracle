# syntax=docker/dockerfile:1

FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    git \
    openssh-client \
    docker.io \
    nodejs \
    npm \
    build-essential \
    procps \
    libjpeg-dev \
    zlib1g-dev \
    libfreetype6-dev \
    liblcms2-dev \
    libtiff-dev \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /root/.ssh \
    && ssh-keyscan github.com >> /root/.ssh/known_hosts

ADD https://astral.sh/uv/install.sh /uv-installer.sh
RUN sh /uv-installer.sh && rm /uv-installer.sh
ENV PATH="/root/.local/bin:$PATH"

WORKDIR /home/joshsymonds/Work/your-company/product-oracle

ARG GITHUB_TOKEN
RUN if [ -n "$GITHUB_TOKEN" ]; then \
      git config --global url."https://${GITHUB_TOKEN}@github.com/".insteadOf "https://github.com/"; \
    else \
      echo "Building without GITHUB_TOKEN; ensure SSH agent forwarding is enabled for private dependencies if needed."; \
    fi

COPY pyproject.toml uv.lock ./

RUN --mount=type=ssh \
    if [ -z "$GITHUB_TOKEN" ]; then \
      git config --global url."ssh://git@github.com/".insteadOf "https://github.com/"; \
    fi && \
    uv sync --frozen --no-dev --no-install-project

COPY src/ ./src/
COPY run_slack_bot.py ./run_slack_bot.py
COPY langgraph.json ./langgraph.json
COPY resources/ ./resources/

RUN uv sync --frozen --no-dev \
    && chmod +x run_slack_bot.py

# Build Google Drive MCP server (Node.js)
RUN echo "=== Building Google Drive MCP Server ===" && \
    cd resources/mcp-gdrive-main && \
    npm ci && \
    npm run build && \
    chmod +x dist/index.js && \
    echo "✓ Google Drive MCP server built successfully"

# Verify MCP servers are ready
RUN echo "=== Verifying MCP Installations ===" && \
    echo "1. Checking mcp-atlassian (pip package):" && \
    ls -la .venv/bin/mcp-atlassian && \
    echo "2. Checking Google Drive MCP server:" && \
    ls -la resources/mcp-gdrive-main/dist/index.js && \
    echo "3. Node.js version:" && \
    node --version && \
    echo "✓ All MCP servers verified"

ENV PATH="/home/joshsymonds/Work/your-company/product-oracle/.venv/bin:$PATH" \
    PYTHONPATH="/home/joshsymonds/Work/your-company/product-oracle:${PYTHONPATH:-}" \
    HOME=/tmp

EXPOSE 8080

RUN printf '#!/bin/sh\npgrep -f run_slack_bot.py >/dev/null || exit 1\n' > /healthcheck.sh \
    && chmod +x /healthcheck.sh

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=7 CMD ["/healthcheck.sh"]

ENTRYPOINT ["/home/joshsymonds/Work/your-company/product-oracle/run_slack_bot.py"]
