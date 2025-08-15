"""
Logging configuration and utilities for UNAAS.

This module provides comprehensive logging capabilities with structured logging,
performance monitoring, and integration with external monitoring systems.
"""

import logging
import logging.config
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Dict, Optional, Union
from uuid import uuid4

import structlog
from structlog.stdlib import LoggerFactory

from .config import get_settings
from .exceptions import UNAASException


class UNAASLogger:
    """Enhanced logger with UNAAS-specific functionality."""
    
    def __init__(self, name: str):
        self.name = name
        self._logger = structlog.get_logger(name)
        self._correlation_id: Optional[str] = None
    
    def set_correlation_id(self, correlation_id: str):
        """Set correlation ID for request tracking."""
        self._correlation_id = correlation_id
        self._logger = self._logger.bind(correlation_id=correlation_id)
    
    def get_correlation_id(self) -> Optional[str]:
        """Get current correlation ID."""
        return self._correlation_id
    
    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self._logger.debug(message, **kwargs)
    
    def info(self, message: str, **kwargs):
        """Log info message."""
        self._logger.info(message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self._logger.warning(message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error message."""
        self._logger.error(message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self._logger.critical(message, **kwargs)
    
    def exception(self, message: str, exc_info: Optional[Exception] = None, **kwargs):
        """Log exception with traceback."""
        if exc_info is None:
            exc_info = sys.exc_info()[1]
        
        if isinstance(exc_info, UNAASException):
            kwargs.update(exc_info.to_dict())
        
        self._logger.exception(message, exc_info=exc_info, **kwargs)
    
    def log_task_start(self, task_id: str, task_type: str, **kwargs):
        """Log task start."""
        self.info(
            "Task started",
            task_id=task_id,
            task_type=task_type,
            event_type="task_start",
            **kwargs
        )
    
    def log_task_complete(self, task_id: str, duration: float, **kwargs):
        """Log task completion."""
        self.info(
            "Task completed",
            task_id=task_id,
            duration=duration,
            event_type="task_complete",
            **kwargs
        )
    
    def log_task_error(self, task_id: str, error: Exception, **kwargs):
        """Log task error."""
        self.error(
            "Task failed",
            task_id=task_id,
            error=str(error),
            event_type="task_error",
            **kwargs
        )
    
    def log_agent_action(self, agent_id: str, action: str, **kwargs):
        """Log agent action."""
        self.info(
            "Agent action",
            agent_id=agent_id,
            action=action,
            event_type="agent_action",
            **kwargs
        )
    
    def log_memory_operation(self, operation: str, memory_type: str, **kwargs):
        """Log memory operation."""
        self.debug(
            "Memory operation",
            operation=operation,
            memory_type=memory_type,
            event_type="memory_operation",
            **kwargs
        )
    
    def log_api_request(self, method: str, url: str, status_code: int, duration: float, **kwargs):
        """Log API request."""
        self.info(
            "API request",
            method=method,
            url=url,
            status_code=status_code,
            duration=duration,
            event_type="api_request",
            **kwargs
        )
    
    def log_performance_metric(self, metric_name: str, value: float, unit: str = "", **kwargs):
        """Log performance metric."""
        self.info(
            "Performance metric",
            metric_name=metric_name,
            value=value,
            unit=unit,
            event_type="performance_metric",
            **kwargs
        )


class PerformanceLogger:
    """Logger for performance monitoring."""
    
    def __init__(self, logger: UNAASLogger):
        self.logger = logger
    
    @contextmanager
    def time_operation(self, operation_name: str, **kwargs):
        """Context manager for timing operations."""
        start_time = time.time()
        operation_id = str(uuid4())
        
        self.logger.debug(
            f"Starting {operation_name}",
            operation_id=operation_id,
            operation_name=operation_name,
            **kwargs
        )
        
        try:
            yield operation_id
        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(
                f"Operation {operation_name} failed",
                operation_id=operation_id,
                operation_name=operation_name,
                duration=duration,
                error=str(e),
                **kwargs
            )
            raise
        else:
            duration = time.time() - start_time
            self.logger.info(
                f"Completed {operation_name}",
                operation_id=operation_id,
                operation_name=operation_name,
                duration=duration,
                **kwargs
            )


def performance_monitor(operation_name: Optional[str] = None):
    """Decorator for monitoring function performance."""
    def decorator(func):
        nonlocal operation_name
        if operation_name is None:
            operation_name = f"{func.__module__}.{func.__name__}"
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = get_logger(func.__module__)
            perf_logger = PerformanceLogger(logger)
            
            with perf_logger.time_operation(operation_name):
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


class LoggingMiddleware:
    """Middleware for request/response logging."""
    
    def __init__(self, logger: UNAASLogger):
        self.logger = logger
    
    async def __call__(self, request, call_next):
        """Process request and log details."""
        correlation_id = str(uuid4())
        self.logger.set_correlation_id(correlation_id)
        
        start_time = time.time()
        
        # Log request
        self.logger.info(
            "Request started",
            method=request.method,
            url=str(request.url),
            headers=dict(request.headers),
            correlation_id=correlation_id
        )
        
        try:
            response = await call_next(request)
            duration = time.time() - start_time
            
            # Log response
            self.logger.info(
                "Request completed",
                method=request.method,
                url=str(request.url),
                status_code=response.status_code,
                duration=duration,
                correlation_id=correlation_id
            )
            
            return response
        
        except Exception as e:
            duration = time.time() - start_time
            
            # Log error
            self.logger.error(
                "Request failed",
                method=request.method,
                url=str(request.url),
                duration=duration,
                error=str(e),
                correlation_id=correlation_id
            )
            raise


def configure_logging():
    """Configure structured logging for UNAAS."""
    settings = get_settings()
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() if settings.monitoring.log_format == "json"
            else structlog.dev.ConsoleRenderer(),
        ],
        context_class=dict,
        logger_factory=LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure standard logging
    log_config = settings.get_log_config()
    logging.config.dictConfig(log_config)
    
    # Set up root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.monitoring.log_level.upper()))


def get_logger(name: str) -> UNAASLogger:
    """Get a logger instance."""
    return UNAASLogger(name)


class AuditLogger:
    """Logger for audit events."""
    
    def __init__(self):
        self.logger = get_logger("unaas.audit")
    
    def log_user_action(
        self,
        user_id: str,
        action: str,
        resource: str,
        result: str,
        **kwargs
    ):
        """Log user action for audit purposes."""
        self.logger.info(
            "User action",
            user_id=user_id,
            action=action,
            resource=resource,
            result=result,
            event_type="user_action",
            timestamp=datetime.utcnow().isoformat(),
            **kwargs
        )
    
    def log_system_event(
        self,
        event_type: str,
        description: str,
        severity: str = "info",
        **kwargs
    ):
        """Log system event for audit purposes."""
        log_method = getattr(self.logger, severity.lower(), self.logger.info)
        log_method(
            "System event",
            event_type=event_type,
            description=description,
            severity=severity,
            timestamp=datetime.utcnow().isoformat(),
            **kwargs
        )
    
    def log_security_event(
        self,
        event_type: str,
        description: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        **kwargs
    ):
        """Log security event for audit purposes."""
        self.logger.warning(
            "Security event",
            event_type=event_type,
            description=description,
            user_id=user_id,
            ip_address=ip_address,
            severity="warning",
            timestamp=datetime.utcnow().isoformat(),
            **kwargs
        )


class MetricsLogger:
    """Logger for metrics and monitoring."""
    
    def __init__(self):
        self.logger = get_logger("unaas.metrics")
    
    def log_counter(self, name: str, value: int = 1, tags: Optional[Dict[str, str]] = None):
        """Log counter metric."""
        self.logger.info(
            "Counter metric",
            metric_type="counter",
            metric_name=name,
            value=value,
            tags=tags or {},
            timestamp=datetime.utcnow().isoformat()
        )
    
    def log_gauge(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Log gauge metric."""
        self.logger.info(
            "Gauge metric",
            metric_type="gauge",
            metric_name=name,
            value=value,
            tags=tags or {},
            timestamp=datetime.utcnow().isoformat()
        )
    
    def log_histogram(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Log histogram metric."""
        self.logger.info(
            "Histogram metric",
            metric_type="histogram",
            metric_name=name,
            value=value,
            tags=tags or {},
            timestamp=datetime.utcnow().isoformat()
        )
    
    def log_timer(self, name: str, duration: float, tags: Optional[Dict[str, str]] = None):
        """Log timer metric."""
        self.logger.info(
            "Timer metric",
            metric_type="timer",
            metric_name=name,
            duration=duration,
            tags=tags or {},
            timestamp=datetime.utcnow().isoformat()
        )


# Global instances
audit_logger = AuditLogger()
metrics_logger = MetricsLogger()


def get_audit_logger() -> AuditLogger:
    """Get audit logger instance."""
    return audit_logger


def get_metrics_logger() -> MetricsLogger:
    """Get metrics logger instance."""
    return metrics_logger

