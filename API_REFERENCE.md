# UNAAS API Reference

**Complete API Reference for the Unbreakable Non-Amnesia Agent System**

---

## Table of Contents

1. [Overview](#overview)
2. [Authentication](#authentication)
3. [System Management API](#system-management-api)
4. [Task Execution API](#task-execution-api)
5. [Memory System API](#memory-system-api)
6. [Health Monitoring API](#health-monitoring-api)
7. [Error Handling API](#error-handling-api)
8. [Agent Management API](#agent-management-api)
9. [Configuration API](#configuration-api)
10. [WebSocket API](#websocket-api)
11. [Error Codes](#error-codes)
12. [Rate Limiting](#rate-limiting)
13. [SDK Examples](#sdk-examples)

---

## Overview

The UNAAS API provides comprehensive programmatic access to all system capabilities, enabling external applications to submit tasks, monitor system health, query memory systems, and manage system configuration. The API follows REST principles and uses JSON for data exchange.

### Base URL

```
Production: https://api.unaas.ai/v1
Development: http://localhost:8000/v1
```

### API Versioning

The API uses URL-based versioning. The current version is `v1`. Future versions will be introduced as `v2`, `v3`, etc., with backward compatibility maintained for at least one major version.

### Content Types

- **Request Content-Type**: `application/json`
- **Response Content-Type**: `application/json`
- **File Upload Content-Type**: `multipart/form-data`

### Response Format

All API responses follow a consistent format:

```json
{
  "success": true,
  "data": {
    // Response data
  },
  "meta": {
    "timestamp": "2024-12-08T10:30:00Z",
    "request_id": "req_123456789",
    "version": "v1"
  }
}
```

Error responses:

```json
{
  "success": false,
  "error": {
    "code": "INVALID_REQUEST",
    "message": "The request is invalid",
    "details": {
      "field": "task_type",
      "reason": "Unknown task type specified"
    }
  },
  "meta": {
    "timestamp": "2024-12-08T10:30:00Z",
    "request_id": "req_123456789",
    "version": "v1"
  }
}
```

---

## Authentication

UNAAS uses API key-based authentication for all API requests. API keys must be included in the `Authorization` header using the `Bearer` scheme.

### Obtaining API Keys

```bash
# Create a new API key
curl -X POST https://api.unaas.ai/v1/auth/api-keys \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Application",
    "permissions": ["task:execute", "system:read", "memory:read"],
    "expires_at": "2025-12-31T23:59:59Z"
  }'
```

Response:
```json
{
  "success": true,
  "data": {
    "api_key": "unaas_ak_1234567890abcdef",
    "name": "My Application",
    "permissions": ["task:execute", "system:read", "memory:read"],
    "created_at": "2024-12-08T10:30:00Z",
    "expires_at": "2025-12-31T23:59:59Z"
  }
}
```

### Using API Keys

Include the API key in the Authorization header:

```bash
curl -H "Authorization: Bearer unaas_ak_1234567890abcdef" \
  https://api.unaas.ai/v1/system/status
```

### API Key Permissions

Available permissions:
- `task:execute` - Submit and manage tasks
- `task:read` - View task status and results
- `system:read` - View system status and health
- `system:write` - Modify system configuration
- `memory:read` - Query memory systems
- `memory:write` - Store data in memory systems
- `agent:read` - View agent status
- `agent:write` - Manage agents
- `admin` - Full system access

---

## System Management API

### Get System Status

Retrieve overall system status and health information.

```http
GET /v1/system/status
```

**Response:**
```json
{
  "success": true,
  "data": {
    "state": "running",
    "uptime_seconds": 86400,
    "version": "1.0.0",
    "components": {
      "database": true,
      "message_bus": true,
      "memory_manager": true,
      "error_handler": true,
      "health_monitor": true
    },
    "agents": {
      "conductor": true,
      "auditor": true,
      "workers": 8
    },
    "performance": {
      "tasks_completed_24h": 1250,
      "average_task_duration": 12.5,
      "error_rate_24h": 0.02,
      "memory_usage_mb": 2048,
      "cpu_usage_percent": 45.2
    }
  }
}
```

### Start System

Start the UNAAS system and all components.

```http
POST /v1/system/start
```

**Response:**
```json
{
  "success": true,
  "data": {
    "message": "System startup initiated",
    "startup_id": "startup_123456",
    "estimated_duration": 30
  }
}
```

### Stop System

Gracefully stop the UNAAS system.

```http
POST /v1/system/stop
```

**Request Body:**
```json
{
  "force": false,
  "timeout": 300
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "message": "System shutdown initiated",
    "shutdown_id": "shutdown_123456",
    "estimated_duration": 60
  }
}
```

### Restart System

Restart the UNAAS system with optional configuration reload.

```http
POST /v1/system/restart
```

**Request Body:**
```json
{
  "reload_config": true,
  "force": false,
  "timeout": 300
}
```

---

## Task Execution API

### Submit Task

Submit a new task for execution by the UNAAS system.

```http
POST /v1/tasks
```

**Request Body:**
```json
{
  "type": "web_interaction",
  "description": "Scrape product information from e-commerce site",
  "parameters": {
    "url": "https://example-store.com/products",
    "data_fields": ["name", "price", "description", "availability"],
    "max_pages": 10,
    "rate_limit": 1.0
  },
  "priority": "normal",
  "timeout": 300,
  "callback_url": "https://your-app.com/webhooks/task-complete",
  "metadata": {
    "user_id": "user_123",
    "project_id": "proj_456"
  }
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "task_id": "task_789012345",
    "status": "queued",
    "created_at": "2024-12-08T10:30:00Z",
    "estimated_completion": "2024-12-08T10:35:00Z",
    "assigned_agent": null
  }
}
```

### Get Task Status

Retrieve the current status and progress of a task.

```http
GET /v1/tasks/{task_id}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "task_id": "task_789012345",
    "status": "running",
    "progress": 65,
    "created_at": "2024-12-08T10:30:00Z",
    "started_at": "2024-12-08T10:30:15Z",
    "estimated_completion": "2024-12-08T10:35:00Z",
    "assigned_agent": "web_agent_1",
    "current_step": "Extracting product data from page 7 of 10",
    "intermediate_results": {
      "products_found": 142,
      "pages_processed": 6,
      "errors_encountered": 0
    }
  }
}
```

### Get Task Results

Retrieve the results of a completed task.

```http
GET /v1/tasks/{task_id}/results
```

**Response:**
```json
{
  "success": true,
  "data": {
    "task_id": "task_789012345",
    "status": "completed",
    "results": {
      "products": [
        {
          "name": "Wireless Headphones",
          "price": "$99.99",
          "description": "High-quality wireless headphones with noise cancellation",
          "availability": "In Stock"
        }
        // ... more products
      ],
      "summary": {
        "total_products": 156,
        "pages_processed": 10,
        "processing_time": 245.7,
        "success_rate": 1.0
      }
    },
    "completed_at": "2024-12-08T10:34:05Z",
    "execution_time": 245.7
  }
}
```

### Cancel Task

Cancel a running or queued task.

```http
DELETE /v1/tasks/{task_id}
```

**Request Body:**
```json
{
  "reason": "User requested cancellation",
  "force": false
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "task_id": "task_789012345",
    "status": "cancelled",
    "cancelled_at": "2024-12-08T10:32:00Z",
    "reason": "User requested cancellation"
  }
}
```

### List Tasks

Retrieve a list of tasks with filtering and pagination.

```http
GET /v1/tasks?status=completed&limit=50&offset=0&sort=created_at:desc
```

**Query Parameters:**
- `status` - Filter by task status (queued, running, completed, failed, cancelled)
- `type` - Filter by task type
- `agent` - Filter by assigned agent
- `created_after` - Filter by creation date (ISO 8601)
- `created_before` - Filter by creation date (ISO 8601)
- `limit` - Number of results to return (default: 20, max: 100)
- `offset` - Number of results to skip
- `sort` - Sort field and direction (e.g., created_at:desc)

**Response:**
```json
{
  "success": true,
  "data": {
    "tasks": [
      {
        "task_id": "task_789012345",
        "type": "web_interaction",
        "status": "completed",
        "created_at": "2024-12-08T10:30:00Z",
        "completed_at": "2024-12-08T10:34:05Z",
        "execution_time": 245.7
      }
      // ... more tasks
    ],
    "pagination": {
      "total": 1250,
      "limit": 50,
      "offset": 0,
      "has_more": true
    }
  }
}
```

### Bulk Task Operations

Submit multiple tasks in a single request.

```http
POST /v1/tasks/bulk
```

**Request Body:**
```json
{
  "tasks": [
    {
      "type": "data_processing",
      "description": "Analyze sales data",
      "parameters": {
        "data_source": "sales_db",
        "analysis_type": "trend_analysis"
      }
    },
    {
      "type": "web_interaction",
      "description": "Check website status",
      "parameters": {
        "url": "https://example.com",
        "check_type": "availability"
      }
    }
  ],
  "execution_mode": "parallel"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "batch_id": "batch_123456",
    "tasks": [
      {
        "task_id": "task_789012346",
        "status": "queued"
      },
      {
        "task_id": "task_789012347",
        "status": "queued"
      }
    ],
    "total_tasks": 2,
    "estimated_completion": "2024-12-08T10:40:00Z"
  }
}
```

---

## Memory System API

### Search Episodic Memory

Search for past task execution records.

```http
GET /v1/memory/episodic/search?query=web%20scraping&limit=10
```

**Query Parameters:**
- `query` - Search query (semantic search)
- `task_type` - Filter by task type
- `agent_id` - Filter by agent
- `success` - Filter by success status (true/false)
- `date_from` - Filter by date range
- `date_to` - Filter by date range
- `limit` - Number of results (default: 10, max: 100)

**Response:**
```json
{
  "success": true,
  "data": {
    "memories": [
      {
        "memory_id": "mem_123456",
        "task_id": "task_789012345",
        "agent_id": "web_agent_1",
        "episode_type": "web_scraping",
        "context": {
          "url": "https://example-store.com",
          "data_type": "product_info"
        },
        "actions": [
          {
            "action": "navigate",
            "details": "Opened target URL",
            "timestamp": "2024-12-08T10:30:15Z"
          },
          {
            "action": "extract",
            "details": "Found 156 products",
            "timestamp": "2024-12-08T10:32:30Z"
          }
        ],
        "outcomes": {
          "products_extracted": 156,
          "success_rate": 1.0,
          "execution_time": 245.7
        },
        "success": true,
        "created_at": "2024-12-08T10:34:05Z",
        "relevance_score": 0.95
      }
    ],
    "total_results": 25,
    "search_time": 0.045
  }
}
```

### Store Episodic Memory

Store a new episodic memory record.

```http
POST /v1/memory/episodic
```

**Request Body:**
```json
{
  "task_id": "task_789012345",
  "agent_id": "web_agent_1",
  "episode_type": "web_scraping",
  "context": {
    "url": "https://example-store.com",
    "data_type": "product_info",
    "user_agent": "UNAAS/1.0"
  },
  "actions": [
    {
      "action": "navigate",
      "details": "Opened target URL",
      "timestamp": "2024-12-08T10:30:15Z",
      "duration": 2.3
    },
    {
      "action": "extract",
      "details": "Found 156 products using CSS selectors",
      "timestamp": "2024-12-08T10:32:30Z",
      "duration": 135.2
    }
  ],
  "outcomes": {
    "products_extracted": 156,
    "success_rate": 1.0,
    "execution_time": 245.7,
    "data_quality": "high"
  },
  "success": true,
  "duration": 245.7
}
```

### Search Procedural Memory

Search for learned skills and procedures.

```http
GET /v1/memory/procedural/search?query=web%20scraping&limit=10
```

**Response:**
```json
{
  "success": true,
  "data": {
    "skills": [
      {
        "skill_id": "skill_123456",
        "skill_name": "ecommerce_product_extraction",
        "description": "Extract product information from e-commerce websites",
        "procedure": [
          "Navigate to product listing page",
          "Identify product containers using CSS selectors",
          "Extract name, price, description for each product",
          "Handle pagination to get all products",
          "Validate and clean extracted data"
        ],
        "success_rate": 0.96,
        "usage_count": 45,
        "context_requirements": {
          "site_type": "ecommerce",
          "product_pages": true,
          "javascript_enabled": true
        },
        "created_at": "2024-11-15T09:20:00Z",
        "last_used": "2024-12-08T10:30:00Z",
        "relevance_score": 0.92
      }
    ],
    "total_results": 8,
    "search_time": 0.032
  }
}
```

### Store Procedural Memory

Store a new skill or procedure.

```http
POST /v1/memory/procedural
```

**Request Body:**
```json
{
  "skill_name": "api_data_extraction",
  "description": "Extract data from REST APIs with authentication",
  "procedure": [
    "Authenticate using provided credentials",
    "Make initial API request to get data structure",
    "Implement pagination handling if needed",
    "Extract and normalize data fields",
    "Handle rate limiting and retries",
    "Validate data completeness and quality"
  ],
  "success_rate": 0.98,
  "context_requirements": {
    "api_type": "REST",
    "authentication": "required",
    "rate_limiting": "present"
  },
  "tags": ["api", "data_extraction", "authentication"]
}
```

### Search Semantic Memory

Search the knowledge graph for facts and relationships.

```http
GET /v1/memory/semantic/search?query=rate%20limiting&limit=10
```

**Response:**
```json
{
  "success": true,
  "data": {
    "facts": [
      {
        "fact_id": "fact_123456",
        "fact": "Rate limiting prevents API abuse and ensures fair usage",
        "category": "web_development",
        "confidence": 0.95,
        "source": "api_documentation",
        "relationships": [
          {
            "type": "related_to",
            "target": "API throttling"
          },
          {
            "type": "prevents",
            "target": "service_overload"
          }
        ],
        "created_at": "2024-11-20T14:30:00Z",
        "relevance_score": 0.88
      }
    ],
    "total_results": 12,
    "search_time": 0.028
  }
}
```

### Memory Statistics

Get comprehensive memory system statistics.

```http
GET /v1/memory/statistics
```

**Response:**
```json
{
  "success": true,
  "data": {
    "episodic_memory": {
      "total_episodes": 15420,
      "successful_episodes": 14876,
      "success_rate": 0.965,
      "average_duration": 45.2,
      "storage_size_mb": 2048,
      "oldest_episode": "2024-01-15T10:00:00Z",
      "newest_episode": "2024-12-08T10:34:05Z"
    },
    "procedural_memory": {
      "total_skills": 342,
      "active_skills": 298,
      "average_success_rate": 0.92,
      "most_used_skill": "web_data_extraction",
      "newest_skill": "2024-12-07T16:20:00Z"
    },
    "semantic_memory": {
      "total_facts": 8750,
      "total_relationships": 12340,
      "knowledge_domains": 45,
      "average_confidence": 0.87,
      "graph_density": 0.34
    },
    "consolidation": {
      "last_run": "2024-12-08T06:00:00Z",
      "episodes_processed": 156,
      "skills_created": 3,
      "facts_extracted": 12,
      "next_run": "2024-12-09T06:00:00Z"
    }
  }
}
```

---

## Health Monitoring API

### System Health

Get comprehensive system health information.

```http
GET /v1/health
```

**Response:**
```json
{
  "success": true,
  "data": {
    "overall_status": "healthy",
    "last_check": "2024-12-08T10:35:00Z",
    "checks": {
      "database_connectivity": {
        "status": "healthy",
        "response_time": 12.5,
        "last_check": "2024-12-08T10:35:00Z"
      },
      "memory_usage": {
        "status": "healthy",
        "current_usage": 65.2,
        "threshold": 80.0,
        "last_check": "2024-12-08T10:35:00Z"
      },
      "disk_space": {
        "status": "warning",
        "current_usage": 82.1,
        "threshold": 85.0,
        "last_check": "2024-12-08T10:35:00Z"
      },
      "task_processing": {
        "status": "healthy",
        "queue_size": 5,
        "processing_rate": 12.3,
        "last_check": "2024-12-08T10:35:00Z"
      },
      "agent_health": {
        "status": "healthy",
        "active_agents": 8,
        "total_agents": 8,
        "last_check": "2024-12-08T10:35:00Z"
      }
    },
    "metrics": {
      "uptime_seconds": 86400,
      "cpu_usage_percent": 45.2,
      "memory_usage_percent": 65.2,
      "disk_usage_percent": 82.1,
      "network_io_mbps": 15.7,
      "tasks_per_minute": 12.3,
      "error_rate_percent": 2.1
    }
  }
}
```

### Performance Metrics

Get detailed performance metrics and trends.

```http
GET /v1/health/metrics?period=24h&granularity=1h
```

**Query Parameters:**
- `period` - Time period (1h, 6h, 24h, 7d, 30d)
- `granularity` - Data point interval (1m, 5m, 15m, 1h, 1d)
- `metrics` - Specific metrics to include (comma-separated)

**Response:**
```json
{
  "success": true,
  "data": {
    "period": "24h",
    "granularity": "1h",
    "data_points": 24,
    "metrics": {
      "cpu_usage": {
        "current": 45.2,
        "average": 42.8,
        "min": 28.1,
        "max": 67.3,
        "trend": "stable",
        "data": [
          {"timestamp": "2024-12-07T10:00:00Z", "value": 38.5},
          {"timestamp": "2024-12-07T11:00:00Z", "value": 41.2}
          // ... more data points
        ]
      },
      "memory_usage": {
        "current": 65.2,
        "average": 63.1,
        "min": 58.7,
        "max": 71.4,
        "trend": "increasing",
        "data": [
          {"timestamp": "2024-12-07T10:00:00Z", "value": 60.1},
          {"timestamp": "2024-12-07T11:00:00Z", "value": 61.8}
          // ... more data points
        ]
      },
      "task_throughput": {
        "current": 12.3,
        "average": 11.8,
        "min": 8.2,
        "max": 15.7,
        "trend": "stable",
        "data": [
          {"timestamp": "2024-12-07T10:00:00Z", "value": 10.5},
          {"timestamp": "2024-12-07T11:00:00Z", "value": 12.1}
          // ... more data points
        ]
      }
    }
  }
}
```

### Health Alerts

Get current health alerts and warnings.

```http
GET /v1/health/alerts?status=active&severity=warning,critical
```

**Response:**
```json
{
  "success": true,
  "data": {
    "alerts": [
      {
        "alert_id": "alert_123456",
        "severity": "warning",
        "status": "active",
        "title": "High Disk Usage",
        "description": "Disk usage has exceeded 80% threshold",
        "metric": "disk_usage",
        "current_value": 82.1,
        "threshold": 80.0,
        "created_at": "2024-12-08T09:45:00Z",
        "last_updated": "2024-12-08T10:35:00Z",
        "actions_taken": [
          "Automated cleanup of temporary files",
          "Notification sent to administrators"
        ]
      }
    ],
    "summary": {
      "total_alerts": 1,
      "critical": 0,
      "warning": 1,
      "info": 0
    }
  }
}
```

---

This API reference provides comprehensive documentation for all UNAAS endpoints, enabling developers to integrate with the system effectively. Each endpoint includes detailed request/response examples, parameter descriptions, and error handling information.

