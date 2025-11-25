# Docker Deployment Guide

Deploy Product Oracle using Docker containers for production, team-wide installations, or isolated development environments.

**Time Required**: 15-20 minutes  
**Difficulty**: Intermediate (requires Docker knowledge)

---

## Prerequisites

### Required Software

- ✅ **Docker**: Version 20.10+ ([installation guide](https://docs.docker.com/get-docker/))
- ✅ **Docker Compose**: Version 2.0+ (typically included with Docker Desktop)
- ✅ **Git**: For cloning repository

**Verify installations**:
```bash
docker --version       # Should show: Docker version 20.10+
docker-compose --version  # Should show: Docker Compose version 2.0+
git --version         # Should show: git version 2.x+
```

### Required Credentials

Before starting, obtain API credentials:
- Anthropic API key
- Slack Bot and App tokens
- HubSpot private app token
- Jira API token and credentials
- Slack user token (for MCP)
- (Optional) Google Drive service account

**Credential setup guide**: [Prerequisites Checklist](../getting-started/PREREQUISITES.md)

---

## Why Docker?

### Benefits

**Production-Ready**:
- Consistent environment across machines
- Isolated dependencies
- Easy scaling and deployment
- Simplified CI/CD integration

**Team Deployment**:
- Standardized setup for all team members
- Version control for infrastructure
- Easy updates and rollbacks

**Cloud-Ready**:
- Deploy to AWS ECS, Google Cloud Run, Azure Container Instances
- Kubernetes-compatible
- Horizontal scaling support

### When to Use Docker

**Use Docker when**:
- ✅ Deploying to production
- ✅ Multiple team members need access
- ✅ Cloud hosting (AWS, GCP, Azure)
- ✅ Consistent environments required
- ✅ Automated deployment pipelines

**Use Local Setup when**:
- Individual testing or development
- Rapid iteration and debugging
- Learning the system first

**Recommendation**: Test with [Local Setup](./LOCAL_SETUP.md) first, then move to Docker for production.

---

## Installation Steps

### 1. Clone Repository

```bash
# Clone Product Oracle
git clone https://github.com/AsherJN/product-oracle.git

# Navigate to project directory
cd product-oracle

# Verify files
ls -la  # Should see: Dockerfile, docker-compose.yml, .dockerignore
```

---

### 2. Review Dockerfile

Product Oracle includes a production-ready Dockerfile:

```dockerfile
# Multi-stage build for optimization
FROM python:3.13-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY pyproject.toml uv.lock ./
COPY src/ ./src/
COPY run_slack_bot.py ./

# Install uv and dependencies
RUN pip install uv && \
    uv pip install --system -e .

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Run bot
CMD ["python", "run_slack_bot.py"]
```

**Key features**:
- Python 3.13 base image
- System-level dependency installation
- Health check endpoint
- Optimized layer caching

**No modifications needed** - Dockerfile is production-ready.

---

### 3. Configure Environment Variables

#### Create .env File

```bash
# Copy template
cp docs/reference/.env.example .env
```

#### Add Required Variables

Edit `.env` with your credentials:

```bash
# Required: Anthropic Claude API
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Required: Slack Bot (Socket Mode)
SLACK_BOT_TOKEN=xoxb-your-bot-token-here
SLACK_APP_TOKEN=xapp-your-app-token-here

# Required: HubSpot Integration  
HUBSPOT_ACCESS_TOKEN=your_hubspot_private_app_token_here

# Required: Jira Integration
JIRA_API_TOKEN=your_jira_api_token_here
JIRA_EMAIL=your-jira-account@company.com
JIRA_SERVER_URL=https://your-company.atlassian.net

# Required: Slack MCP Server
SLACK_USER_TOKEN=xoxp-your-user-oauth-token-here

# Optional: Google Drive (for document analysis)
GDRIVE_SERVICE_ACCOUNT_FILE=/app/service-account-key.json

# Optional: LangSmith (for observability)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
LANGCHAIN_API_KEY=your_langsmith_api_key_here
```

**Important Docker Considerations**:

1. **No quotes needed** around values:
   ```bash
   # Correct
   ANTHROPIC_API_KEY=sk-ant-...
   
   # Wrong
   ANTHROPIC_API_KEY="sk-ant-..."
   ```

2. **File paths are container paths** (not host paths):
   ```bash
   # Container path (correct)
   GDRIVE_SERVICE_ACCOUNT_FILE=/app/service-account-key.json
   
   # Host path (wrong in .env)
   GDRIVE_SERVICE_ACCOUNT_FILE=/Users/you/Desktop/key.json
   ```

3. **Google Drive Service Account**:
   - Place file in project root: `service-account-key.json`
   - Docker will copy to container at `/app/service-account-key.json`
   - Use container path in `.env`

**Where to get credentials**: See individual configuration guides
- [Slack Bot Setup](../configuration/slack-bot/APP_CREATION.md)
- [HubSpot MCP](../configuration/mcp-servers/HUBSPOT.md)
- [Jira MCP](../configuration/mcp-servers/JIRA.md)
- [Slack MCP](../configuration/mcp-servers/SLACK_MCP.md)
- [Google Drive MCP](../configuration/mcp-servers/GDRIVE.md)

**Complete reference**: [ENV_TEMPLATE.md](../reference/ENV_TEMPLATE.md)

---

### 4. Review docker-compose.yml

Product Oracle includes a Docker Compose configuration:

```yaml
version: '3.8'

services:
  product-oracle:
    build: .
    container_name: product-oracle
    env_file: .env
    ports:
      - "8080:8080"
    restart: unless-stopped
    volumes:
      # Optional: Mount service account key
      - ./service-account-key.json:/app/service-account-key.json:ro
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

**Key features**:
- Automatic restart on failure
- Health check monitoring
- Port 8080 exposed for health endpoint
- Read-only volume for service account

**Optional customizations**:

```yaml
# Use pre-built image (instead of building)
services:
  product-oracle:
    image: your-registry/product-oracle:latest
    # Remove 'build: .' line

# Add logging configuration
services:
  product-oracle:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

# Add resource limits
services:
  product-oracle:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
```

---

### 5. Build Docker Image

```bash
# Build image (may take 2-5 minutes first time)
docker-compose build

# Or build directly with docker
docker build -t product-oracle:latest .
```

**Expected output**:
```
[+] Building 120.5s (15/15) FINISHED
 => [internal] load build definition
 => [internal] load .dockerignore
 => [internal] load metadata
 => [stage-0 1/8] FROM python:3.13-slim
 => [stage-0 2/8] WORKDIR /app
 [...]
 => exporting to image
 => => naming to docker.io/library/product-oracle:latest
```

**Build time**: 2-5 minutes (first time), <30 seconds (cached builds)

**If build fails**:
- Verify Docker is running: `docker ps`
- Check Docker resources (4GB RAM minimum recommended)
- Review error messages for missing dependencies

---

### 6. Start Container

#### Using Docker Compose (Recommended)

```bash
# Start in background
docker-compose up -d

# View logs
docker-compose logs -f

# Check status
docker-compose ps
```

**Expected output**:
```
[+] Running 1/1
 ✔ Container product-oracle  Started
```

#### Using Docker Directly

```bash
# Run container
docker run -d \
  --name product-oracle \
  --env-file .env \
  -p 8080:8080 \
  --restart unless-stopped \
  -v $(pwd)/service-account-key.json:/app/service-account-key.json:ro \
  product-oracle:latest

# View logs
docker logs -f product-oracle
```

---

### 7. Verify Deployment

#### Check Container Status

```bash
# List running containers
docker ps

# Should show product-oracle with status "Up"
```

**Expected output**:
```
CONTAINER ID   IMAGE                    STATUS                   PORTS
abc123def456   product-oracle:latest   Up 30 seconds (healthy)  0.0.0.0:8080->8080/tcp
```

#### View Logs

```bash
# Follow logs in real-time
docker-compose logs -f product-oracle

# Or with docker directly
docker logs -f product-oracle
```

**Expected log output**:
```
============================================================
🚀 Product Oracle Slack Bot Starting...
============================================================
Configuration:
  - Mode: Socket Mode (WebSocket)
  - Bot Token: xoxb-...1234
  - App Token: xapp-...5678
============================================================
⚡ Bot is now running! Press Ctrl+C to stop.
============================================================
✅ Health server listening on http://0.0.0.0:8080
```

#### Test Health Endpoint

```bash
# Test from host machine
curl http://localhost:8080/health
```

**Expected**: `{"ok": true}`

---

## Verification

After starting the container, continue with systematic testing:

**→ Proceed to [Verification Guide](./VERIFICATION.md)**

The verification guide covers:
- ✅ Health endpoint testing
- ✅ Environment variable verification
- ✅ MCP server connectivity
- ✅ Slack bot tests
- ✅ First investigation

---

## Container Management

### Common Operations

```bash
# Start container
docker-compose up -d

# Stop container
docker-compose down

# Restart container
docker-compose restart

# View logs
docker-compose logs -f

# Check resource usage
docker stats product-oracle

# Execute command in container
docker-compose exec product-oracle python --version

# Access container shell
docker-compose exec product-oracle bash
```

### Update Deployment

```bash
# Pull latest code
git pull origin main

# Rebuild image
docker-compose build

# Restart with new image
docker-compose up -d
```

### Clean Up

```bash
# Stop and remove container
docker-compose down

# Remove image
docker rmi product-oracle:latest

# Remove all unused Docker resources
docker system prune -a
```

---

## Production Deployment Patterns

### Environment-Specific Configurations

Use different compose files per environment:

**docker-compose.prod.yml**:
```yaml
version: '3.8'

services:
  product-oracle:
    image: your-registry/product-oracle:latest
    env_file: .env.prod
    restart: always
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G
        reservations:
          cpus: '1'
          memory: 2G
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "5"
```

**Deploy to production**:
```bash
docker-compose -f docker-compose.prod.yml up -d
```

---

### Cloud Deployment

#### AWS ECS

```bash
# Build and tag for ECR
docker build -t product-oracle:latest .
docker tag product-oracle:latest 123456789.dkr.ecr.us-west-2.amazonaws.com/product-oracle:latest

# Push to ECR
aws ecr get-login-password --region us-west-2 | docker login --username AWS --password-stdin 123456789.dkr.ecr.us-west-2.amazonaws.com
docker push 123456789.dkr.ecr.us-west-2.amazonaws.com/product-oracle:latest

# Deploy via ECS task definition
aws ecs update-service --cluster your-cluster --service product-oracle --force-new-deployment
```

**Environment variables**: Use AWS Secrets Manager or ECS task definition environment

---

#### Google Cloud Run

```bash
# Build and deploy
gcloud builds submit --tag gcr.io/your-project/product-oracle
gcloud run deploy product-oracle \
  --image gcr.io/your-project/product-oracle \
  --platform managed \
  --region us-central1 \
  --memory 2Gi \
  --env-vars-file .env.prod
```

---

#### Azure Container Instances

```bash
# Build and push to ACR
az acr build --registry yourregistry --image product-oracle:latest .

# Deploy to ACI
az container create \
  --resource-group your-rg \
  --name product-oracle \
  --image yourregistry.azurecr.io/product-oracle:latest \
  --cpu 2 --memory 4 \
  --environment-variables \
    ANTHROPIC_API_KEY=your_key \
    SLACK_BOT_TOKEN=your_token \
    [...]
```

---

### Kubernetes Deployment

**deployment.yaml**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: product-oracle
spec:
  replicas: 1
  selector:
    matchLabels:
      app: product-oracle
  template:
    metadata:
      labels:
        app: product-oracle
    spec:
      containers:
      - name: product-oracle
        image: your-registry/product-oracle:latest
        ports:
        - containerPort: 8080
        envFrom:
        - secretRef:
            name: product-oracle-secrets
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        resources:
          requests:
            memory: "2Gi"
            cpu: "1"
          limits:
            memory: "4Gi"
            cpu: "2"
```

**Deploy**:
```bash
# Create secret from .env
kubectl create secret generic product-oracle-secrets --from-env-file=.env

# Deploy
kubectl apply -f deployment.yaml

# Expose service (if needed)
kubectl expose deployment product-oracle --type=LoadBalancer --port=8080
```

---

## Monitoring & Logging

### Health Checks

Docker includes automated health monitoring:

```bash
# Check health status
docker inspect --format='{{.State.Health.Status}}' product-oracle

# View health check logs
docker inspect --format='{{range .State.Health.Log}}{{.Output}}{{end}}' product-oracle
```

**Health check runs every 30 seconds**:
- ✅ Healthy: Container responding correctly
- ⚠️ Unhealthy: 3 consecutive failures triggers restart

---

### Logging Best Practices

**View logs**:
```bash
# Real-time logs
docker-compose logs -f

# Last 100 lines
docker-compose logs --tail=100

# Logs from specific time
docker-compose logs --since 2024-01-01T00:00:00
```

**Configure log rotation** in docker-compose.yml:
```yaml
services:
  product-oracle:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

**Send logs to external service**:
```yaml
logging:
  driver: "syslog"
  options:
    syslog-address: "tcp://logs.example.com:514"
```

---

### Resource Monitoring

```bash
# Real-time resource usage
docker stats product-oracle

# Detailed container info
docker inspect product-oracle

# System-wide resource usage
docker system df
```

---

## Troubleshooting

### Container Won't Start

**Symptom**: Container immediately exits

**Solutions**:

```bash
# Check logs for errors
docker-compose logs product-oracle

# Common issues:
# 1. Missing environment variables
docker-compose exec product-oracle env | grep ANTHROPIC_API_KEY

# 2. Port conflicts
lsof -i :8080  # Check if port in use

# 3. Permission issues
ls -la service-account-key.json  # Should be readable
```

---

### Health Check Failures

**Symptom**: Container shows as "unhealthy"

**Solutions**:

```bash
# Test health endpoint manually
docker-compose exec product-oracle curl http://localhost:8080/health

# Check if bot is running
docker-compose exec product-oracle ps aux | grep python

# View detailed health logs
docker inspect product-oracle | grep -A 20 Health
```

---

### Environment Variables Not Loading

**Symptom**: Bot fails with "environment variable not set"

**Solutions**:

```bash
# Verify .env file exists
ls -la .env

# Check variables in container
docker-compose exec product-oracle env | grep SLACK

# Rebuild with --no-cache
docker-compose build --no-cache
docker-compose up -d
```

---

### Out of Memory

**Symptom**: Container crashes, logs show memory errors

**Solutions**:

```bash
# Check memory usage
docker stats product-oracle

# Increase Docker memory limit (Docker Desktop)
# Settings → Resources → Memory → 4GB minimum

# Add resource limits in docker-compose.yml
services:
  product-oracle:
    deploy:
      resources:
        limits:
          memory: 4G
```

---

### Network Issues

**Symptom**: Can't connect to external APIs

**Solutions**:

```bash
# Test network from container
docker-compose exec product-oracle curl https://api.anthropic.com
docker-compose exec product-oracle curl https://slack.com

# Check DNS resolution
docker-compose exec product-oracle nslookup api.anthropic.com

# Verify firewall allows outbound HTTPS
# Port 443 must be open
```

---

## Security Best Practices

### Secrets Management

**DO NOT** commit `.env` file to version control:

```bash
# Ensure .env is in .gitignore
echo ".env" >> .gitignore

# Verify not tracked
git status | grep .env  # Should show nothing
```

**Production**: Use external secret management:
- AWS Secrets Manager
- Google Secret Manager
- Azure Key Vault
- Kubernetes Secrets
- HashiCorp Vault

---

### Container Security

**Run as non-root user** (add to Dockerfile):
```dockerfile
# Create non-root user
RUN useradd -m -u 1000 app && chown -R app:app /app
USER app
```

**Scan for vulnerabilities**:
```bash
# Using Docker Scout
docker scout cves product-oracle:latest

# Using Trivy
trivy image product-oracle:latest
```

---

### Network Isolation

```yaml
# docker-compose.yml with network isolation
version: '3.8'

services:
  product-oracle:
    build: .
    networks:
      - internal
    # No exposed ports except health check

networks:
  internal:
    driver: bridge
```

---

## Performance Optimization

### Image Size Optimization

Current Dockerfile uses multi-stage build and slim base image.

**Check image size**:
```bash
docker images product-oracle
# Should be ~500MB-1GB
```

**Further optimization**:
- Use `.dockerignore` to exclude unnecessary files
- Combine RUN commands to reduce layers
- Remove build dependencies after installation

---

### Build Caching

```bash
# Leverage cache for faster rebuilds
docker-compose build

# Force clean build
docker-compose build --no-cache

# Use BuildKit for better caching
DOCKER_BUILDKIT=1 docker build -t product-oracle:latest .
```

---

## Related Documentation

**Installation**:
- [Local Setup](./LOCAL_SETUP.md) - Alternative installation method
- [Verification Guide](./VERIFICATION.md) - Test installation
- [Prerequisites](../getting-started/PREREQUISITES.md) - Requirements

**Configuration**:
- [Environment Variables](../reference/ENV_TEMPLATE.md) - Complete reference
- [MCP Servers](../configuration/mcp-servers/OVERVIEW.md) - Data sources
- [Slack Bot Setup](../configuration/slack-bot/APP_CREATION.md) - Bot configuration

**Deployment**:
- [Running the Bot](../configuration/slack-bot/RUNNING_BOT.md) - Production patterns
- [Troubleshooting](../guides/TROUBLESHOOTING.md) - Common issues
- [Security Guide](../guides/SECURITY.md) - Security best practices

---

**Docker deployment complete!** → Continue to [Verification Guide](./VERIFICATION.md) to test your installation.
