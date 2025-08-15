# UNAAS Deployment Guide

**Complete Guide for Deploying the Unbreakable Non-Amnesia Agent System**

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation Methods](#installation-methods)
3. [Configuration](#configuration)
4. [Database Setup](#database-setup)
5. [Local Development Deployment](#local-development-deployment)
6. [Production Deployment](#production-deployment)
7. [Docker Deployment](#docker-deployment)
8. [Kubernetes Deployment](#kubernetes-deployment)
9. [Monitoring and Logging](#monitoring-and-logging)
10. [Security Configuration](#security-configuration)
11. [Performance Tuning](#performance-tuning)
12. [Backup and Recovery](#backup-and-recovery)
13. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### System Requirements

**Minimum Requirements:**
- CPU: 2 cores, 2.0 GHz
- RAM: 4 GB
- Storage: 20 GB available space
- Network: Stable internet connection

**Recommended Requirements:**
- CPU: 4+ cores, 2.5+ GHz
- RAM: 8+ GB
- Storage: 50+ GB SSD
- Network: High-speed internet connection

**Production Requirements:**
- CPU: 8+ cores, 3.0+ GHz
- RAM: 16+ GB
- Storage: 100+ GB SSD with backup
- Network: Redundant high-speed connections

### Software Dependencies

**Required Software:**
- Python 3.11 or higher
- PostgreSQL 13+ (or SQLite for development)
- Redis 6+ (optional, for distributed deployments)
- Git (for source code management)

**Optional Software:**
- Docker and Docker Compose (for containerized deployment)
- Kubernetes (for orchestrated deployment)
- Nginx (for reverse proxy and load balancing)
- Prometheus and Grafana (for monitoring)

### Operating System Support

**Supported Platforms:**
- Ubuntu 20.04 LTS or higher
- CentOS 8 or higher
- Red Hat Enterprise Linux 8+
- macOS 11+ (for development)
- Windows 10+ with WSL2 (for development)

---

## Installation Methods

### Method 1: Direct Installation

```bash
# Clone the repository
git clone https://github.com/unaas/unaas.git
cd unaas

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e .

# Verify installation
python -c "import src.unaas; print('UNAAS installed successfully')"
```

### Method 2: Development Installation

```bash
# Clone with development dependencies
git clone https://github.com/unaas/unaas.git
cd unaas

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install with development dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Run tests to verify installation
python run_tests.py
```

### Method 3: Docker Installation

```bash
# Pull the official image
docker pull unaas/unaas:latest

# Or build from source
git clone https://github.com/unaas/unaas.git
cd unaas
docker build -t unaas/unaas:latest .
```

---

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# Database Configuration
DATABASE_URL=postgresql://unaas_user:secure_password@localhost:5432/unaas_db
# Alternative for SQLite (development only)
# DATABASE_URL=sqlite:///./unaas.db

# Redis Configuration (optional)
REDIS_URL=redis://localhost:6379/0

# Security Configuration
SECRET_KEY=your-secret-key-here-change-in-production
API_KEY_SALT=your-api-key-salt-here

# Logging Configuration
LOG_LEVEL=INFO
LOG_FORMAT=structured
LOG_FILE=logs/unaas.log

# Agent Configuration
WORKERS_PER_TYPE=2
MAX_CONCURRENT_TASKS=10
TASK_TIMEOUT=300

# Memory Configuration
MEMORY_CONSOLIDATION_INTERVAL=3600
MAX_EPISODIC_MEMORIES=10000
SEMANTIC_SEARCH_THRESHOLD=0.7

# Health Monitoring
HEALTH_CHECK_INTERVAL=60
METRICS_COLLECTION_INTERVAL=30
ALERT_THRESHOLD_CPU=80
ALERT_THRESHOLD_MEMORY=85
ALERT_THRESHOLD_DISK=90

# Performance Configuration
CONNECTION_POOL_SIZE=10
CONNECTION_POOL_MAX_OVERFLOW=20
MESSAGE_BATCH_SIZE=100
MEMORY_CACHE_SIZE=1000
```

### Configuration File

Create `config/production.yaml`:

```yaml
# UNAAS Production Configuration

database:
  url: "${DATABASE_URL}"
  pool_size: 20
  max_overflow: 50
  pool_timeout: 30
  pool_recycle: 3600
  echo: false

redis:
  url: "${REDIS_URL}"
  connection_pool_size: 10
  socket_timeout: 5
  socket_connect_timeout: 5

agents:
  workers_per_type: 4
  max_concurrent_tasks: 50
  task_timeout: 600
  heartbeat_interval: 30
  restart_on_failure: true
  max_restart_attempts: 3

memory:
  consolidation_interval: 1800
  max_episodic_memories: 50000
  max_procedural_memories: 10000
  max_semantic_memories: 100000
  semantic_search_threshold: 0.75
  memory_cleanup_interval: 86400

monitoring:
  health_check_interval: 30
  metrics_collection_interval: 15
  performance_monitoring: true
  alert_thresholds:
    cpu: 75
    memory: 80
    disk: 85
    task_queue_size: 100
    error_rate: 0.05

logging:
  level: "INFO"
  format: "structured"
  file: "/var/log/unaas/unaas.log"
  max_file_size: "100MB"
  backup_count: 10
  rotation: "daily"

security:
  api_authentication: true
  rate_limiting: true
  request_timeout: 30
  max_request_size: "10MB"
  allowed_origins: ["https://your-domain.com"]

performance:
  async_workers: 8
  connection_pool_size: 20
  message_batch_size: 200
  memory_cache_size: 5000
  enable_compression: true
```

---

## Database Setup

### PostgreSQL Setup

```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt update
sudo apt install postgresql postgresql-contrib

# Start PostgreSQL service
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql << EOF
CREATE DATABASE unaas_db;
CREATE USER unaas_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE unaas_db TO unaas_user;
ALTER USER unaas_user CREATEDB;
\q
EOF

# Initialize UNAAS database schema
python -c "
import asyncio
from src.unaas.core.database import init_database
asyncio.run(init_database())
"
```

### SQLite Setup (Development Only)

```bash
# SQLite setup is automatic - just set the DATABASE_URL
export DATABASE_URL="sqlite:///./unaas.db"

# Initialize database schema
python -c "
import asyncio
from src.unaas.core.database import init_database
asyncio.run(init_database())
"
```

### Database Migration

```bash
# Check current database version
python -c "
import asyncio
from src.unaas.core.database import get_database_version
asyncio.run(get_database_version())
"

# Run database migrations
python -c "
import asyncio
from src.unaas.core.database import migrate_database
asyncio.run(migrate_database())
"
```

---

## Local Development Deployment

### Quick Start

```bash
# Clone and setup
git clone https://github.com/unaas/unaas.git
cd unaas
python3.11 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"

# Setup environment
cp .env.example .env
# Edit .env with your settings

# Initialize database
python -c "
import asyncio
from src.unaas.core.database import init_database
asyncio.run(init_database())
"

# Run the system
python demo.py
```

### Development Server

```bash
# Start development server with auto-reload
python -c "
import asyncio
from src.unaas.utils.system_manager import create_system_manager

async def main():
    system = create_system_manager()
    await system.start()
    print('UNAAS development server started on http://localhost:8000')
    await system.wait_for_shutdown()

asyncio.run(main())
"
```

### Testing

```bash
# Run all tests
python run_tests.py

# Run specific test categories
python -m pytest tests/test_system.py::TestSystemIntegration -v
python -m pytest tests/test_system.py::TestErrorHandling -v

# Run with coverage
pip install pytest-cov
python -m pytest --cov=src/unaas --cov-report=html tests/
```

---

## Production Deployment

### System Preparation

```bash
# Create UNAAS user
sudo useradd -r -s /bin/false unaas
sudo mkdir -p /opt/unaas
sudo mkdir -p /var/log/unaas
sudo mkdir -p /var/lib/unaas
sudo chown -R unaas:unaas /opt/unaas /var/log/unaas /var/lib/unaas

# Install system dependencies
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3.11-dev
sudo apt install -y postgresql postgresql-contrib redis-server
sudo apt install -y nginx supervisor
```

### Application Deployment

```bash
# Deploy application
sudo -u unaas git clone https://github.com/unaas/unaas.git /opt/unaas
cd /opt/unaas
sudo -u unaas python3.11 -m venv venv
sudo -u unaas venv/bin/pip install -e .

# Setup configuration
sudo -u unaas cp config/production.yaml.example config/production.yaml
# Edit configuration file with production settings

# Initialize database
sudo -u unaas venv/bin/python -c "
import asyncio
from src.unaas.core.database import init_database
asyncio.run(init_database())
"
```

### Systemd Service

Create `/etc/systemd/system/unaas.service`:

```ini
[Unit]
Description=UNAAS - Unbreakable Non-Amnesia Agent System
After=network.target postgresql.service redis.service
Wants=postgresql.service redis.service

[Service]
Type=simple
User=unaas
Group=unaas
WorkingDirectory=/opt/unaas
Environment=PATH=/opt/unaas/venv/bin
Environment=UNAAS_CONFIG=/opt/unaas/config/production.yaml
ExecStart=/opt/unaas/venv/bin/python -c "import asyncio; from src.unaas.utils.system_manager import create_system_manager; asyncio.run(create_system_manager().start())"
ExecReload=/bin/kill -HUP $MAINPID
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=unaas

# Security settings
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/log/unaas /var/lib/unaas

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable unaas
sudo systemctl start unaas

# Check status
sudo systemctl status unaas
sudo journalctl -u unaas -f
```

### Nginx Configuration

Create `/etc/nginx/sites-available/unaas`:

```nginx
upstream unaas_backend {
    server 127.0.0.1:8000;
    # Add more servers for load balancing
    # server 127.0.0.1:8001;
    # server 127.0.0.1:8002;
}

server {
    listen 80;
    server_name your-domain.com;
    
    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL configuration
    ssl_certificate /path/to/your/certificate.crt;
    ssl_certificate_key /path/to/your/private.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # Logging
    access_log /var/log/nginx/unaas_access.log;
    error_log /var/log/nginx/unaas_error.log;
    
    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;
    
    # Main application
    location / {
        proxy_pass http://unaas_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
        
        # Buffer settings
        proxy_buffering on;
        proxy_buffer_size 128k;
        proxy_buffers 4 256k;
        proxy_busy_buffers_size 256k;
    }
    
    # Health check endpoint
    location /health {
        proxy_pass http://unaas_backend/health;
        access_log off;
    }
    
    # Static files (if any)
    location /static/ {
        alias /opt/unaas/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/unaas /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## Docker Deployment

### Dockerfile

```dockerfile
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UNAAS_CONFIG=/app/config/production.yaml

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create app user
RUN groupadd -r unaas && useradd -r -g unaas unaas

# Set work directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .
RUN pip install -e .

# Create necessary directories
RUN mkdir -p /app/logs /app/data && \
    chown -R unaas:unaas /app

# Switch to non-root user
USER unaas

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/health')"

# Start application
CMD ["python", "-c", "import asyncio; from src.unaas.utils.system_manager import create_system_manager; asyncio.run(create_system_manager().start())"]
```

### Docker Compose

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  unaas:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://unaas:password@postgres:5432/unaas
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - postgres
      - redis
    volumes:
      - ./logs:/app/logs
      - ./data:/app/data
      - ./config:/app/config
    restart: unless-stopped
    networks:
      - unaas-network

  postgres:
    image: postgres:15
    environment:
      - POSTGRES_DB=unaas
      - POSTGRES_USER=unaas
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql
    restart: unless-stopped
    networks:
      - unaas-network

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data
    restart: unless-stopped
    networks:
      - unaas-network

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - unaas
    restart: unless-stopped
    networks:
      - unaas-network

volumes:
  postgres_data:
  redis_data:

networks:
  unaas-network:
    driver: bridge
```

### Docker Deployment Commands

```bash
# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f unaas

# Scale UNAAS instances
docker-compose up -d --scale unaas=3

# Update application
docker-compose pull
docker-compose up -d

# Backup data
docker-compose exec postgres pg_dump -U unaas unaas > backup.sql

# Restore data
docker-compose exec -T postgres psql -U unaas unaas < backup.sql
```

---

## Kubernetes Deployment

### Namespace

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: unaas
```

### ConfigMap

```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: unaas-config
  namespace: unaas
data:
  production.yaml: |
    database:
      url: "postgresql://unaas:password@postgres:5432/unaas"
      pool_size: 20
    redis:
      url: "redis://redis:6379/0"
    agents:
      workers_per_type: 4
      max_concurrent_tasks: 50
    # ... rest of configuration
```

### Secrets

```yaml
# secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: unaas-secrets
  namespace: unaas
type: Opaque
data:
  database-password: cGFzc3dvcmQ=  # base64 encoded 'password'
  secret-key: eW91ci1zZWNyZXQta2V5  # base64 encoded secret key
```

### PostgreSQL Deployment

```yaml
# postgres.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: unaas
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:15
        env:
        - name: POSTGRES_DB
          value: unaas
        - name: POSTGRES_USER
          value: unaas
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: unaas-secrets
              key: database-password
        ports:
        - containerPort: 5432
        volumeMounts:
        - name: postgres-storage
          mountPath: /var/lib/postgresql/data
      volumes:
      - name: postgres-storage
        persistentVolumeClaim:
          claimName: postgres-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: postgres
  namespace: unaas
spec:
  selector:
    app: postgres
  ports:
  - port: 5432
    targetPort: 5432
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: unaas
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
```

### UNAAS Deployment

```yaml
# unaas.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: unaas
  namespace: unaas
spec:
  replicas: 3
  selector:
    matchLabels:
      app: unaas
  template:
    metadata:
      labels:
        app: unaas
    spec:
      containers:
      - name: unaas
        image: unaas/unaas:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          value: "postgresql://unaas:password@postgres:5432/unaas"
        - name: REDIS_URL
          value: "redis://redis:6379/0"
        - name: SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: unaas-secrets
              key: secret-key
        volumeMounts:
        - name: config
          mountPath: /app/config
        - name: logs
          mountPath: /app/logs
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 60
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
      volumes:
      - name: config
        configMap:
          name: unaas-config
      - name: logs
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: unaas
  namespace: unaas
spec:
  selector:
    app: unaas
  ports:
  - port: 80
    targetPort: 8000
  type: ClusterIP
```

### Ingress

```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: unaas-ingress
  namespace: unaas
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/rate-limit: "100"
spec:
  tls:
  - hosts:
    - your-domain.com
    secretName: unaas-tls
  rules:
  - host: your-domain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: unaas
            port:
              number: 80
```

### Deployment Commands

```bash
# Apply all configurations
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f secrets.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f unaas.yaml
kubectl apply -f ingress.yaml

# Check deployment status
kubectl get pods -n unaas
kubectl get services -n unaas
kubectl get ingress -n unaas

# View logs
kubectl logs -f deployment/unaas -n unaas

# Scale deployment
kubectl scale deployment unaas --replicas=5 -n unaas

# Update deployment
kubectl set image deployment/unaas unaas=unaas/unaas:v2.0.0 -n unaas
```

---

This deployment guide provides comprehensive instructions for deploying UNAAS in various environments, from local development to production Kubernetes clusters. Each deployment method includes specific configurations, security considerations, and operational procedures to ensure reliable and secure operation of the UNAAS system.

