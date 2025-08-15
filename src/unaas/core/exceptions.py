"""
Exception classes for UNAAS.

This module defines a comprehensive hierarchy of exceptions used throughout
the UNAAS system, providing detailed error information and recovery guidance.
"""

from typing import Any, Dict, List, Optional, Union
import traceback
from datetime import datetime
from enum import Enum


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for classification."""
    CONFIGURATION = "configuration"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    VALIDATION = "validation"
    NETWORK = "network"
    DATABASE = "database"
    MEMORY = "memory"
    AGENT = "agent"
    COMMUNICATION = "communication"
    EXTERNAL_SERVICE = "external_service"
    SYSTEM = "system"
    UNKNOWN = "unknown"


class UNAASException(Exception):
    """Base exception class for all UNAAS exceptions."""
    
    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        details: Optional[Dict[str, Any]] = None,
        recovery_suggestions: Optional[List[str]] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or self.__class__.__name__
        self.category = category
        self.severity = severity
        self.details = details or {}
        self.recovery_suggestions = recovery_suggestions or []
        self.cause = cause
        self.timestamp = datetime.utcnow()
        self.traceback_str = traceback.format_exc()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary representation."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "category": self.category.value,
            "severity": self.severity.value,
            "details": self.details,
            "recovery_suggestions": self.recovery_suggestions,
            "timestamp": self.timestamp.isoformat(),
            "traceback": self.traceback_str,
            "cause": str(self.cause) if self.cause else None,
        }
    
    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"
    
    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}("
            f"message='{self.message}', "
            f"error_code='{self.error_code}', "
            f"category={self.category}, "
            f"severity={self.severity})"
        )


# Configuration Exceptions
class ConfigurationError(UNAASException):
    """Raised when there's a configuration error."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.CONFIGURATION,
            severity=ErrorSeverity.HIGH,
            **kwargs
        )


class InvalidConfigurationError(ConfigurationError):
    """Raised when configuration is invalid."""
    pass


class MissingConfigurationError(ConfigurationError):
    """Raised when required configuration is missing."""
    pass


# Authentication and Authorization Exceptions
class AuthenticationError(UNAASException):
    """Raised when authentication fails."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.AUTHENTICATION,
            severity=ErrorSeverity.HIGH,
            **kwargs
        )


class AuthorizationError(UNAASException):
    """Raised when authorization fails."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.AUTHORIZATION,
            severity=ErrorSeverity.HIGH,
            **kwargs
        )


class InvalidTokenError(AuthenticationError):
    """Raised when token is invalid."""
    pass


class ExpiredTokenError(AuthenticationError):
    """Raised when token has expired."""
    pass


# Validation Exceptions
class ValidationError(UNAASException):
    """Raised when data validation fails."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class InvalidInputError(ValidationError):
    """Raised when input data is invalid."""
    pass


class SchemaValidationError(ValidationError):
    """Raised when schema validation fails."""
    pass


# Network Exceptions
class NetworkError(UNAASException):
    """Raised when network operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class ConnectionError(NetworkError):
    """Raised when connection fails."""
    pass


class TimeoutError(NetworkError):
    """Raised when operation times out."""
    pass


class RateLimitError(NetworkError):
    """Raised when rate limit is exceeded."""
    pass


# Database Exceptions
class DatabaseError(UNAASException):
    """Raised when database operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.DATABASE,
            severity=ErrorSeverity.HIGH,
            **kwargs
        )


class DatabaseConnectionError(DatabaseError):
    """Raised when database connection fails."""
    pass


class DatabaseQueryError(DatabaseError):
    """Raised when database query fails."""
    pass


class DatabaseIntegrityError(DatabaseError):
    """Raised when database integrity constraint is violated."""
    pass


# Memory Exceptions
class MemoryError(UNAASException):
    """Raised when memory operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.MEMORY,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class MemoryStorageError(MemoryError):
    """Raised when memory storage fails."""
    pass


class MemoryRetrievalError(MemoryError):
    """Raised when memory retrieval fails."""
    pass


class MemoryCorruptionError(MemoryError):
    """Raised when memory corruption is detected."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            severity=ErrorSeverity.CRITICAL,
            **kwargs
        )


# Agent Exceptions
class AgentError(UNAASException):
    """Raised when agent operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.AGENT,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class AgentNotFoundError(AgentError):
    """Raised when agent is not found."""
    pass


class AgentBusyError(AgentError):
    """Raised when agent is busy."""
    pass


class AgentTimeoutError(AgentError):
    """Raised when agent operation times out."""
    pass


class TaskExecutionError(AgentError):
    """Raised when task execution fails."""
    pass


class TaskValidationError(AgentError):
    """Raised when task validation fails."""
    pass


class SkillNotFoundError(AgentError):
    """Raised when required skill is not found."""
    pass


# Communication Exceptions
class CommunicationError(UNAASException):
    """Raised when communication operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.COMMUNICATION,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class MessageDeliveryError(CommunicationError):
    """Raised when message delivery fails."""
    pass


class MessageFormatError(CommunicationError):
    """Raised when message format is invalid."""
    pass


class ChannelError(CommunicationError):
    """Raised when communication channel fails."""
    pass


# External Service Exceptions
class ExternalServiceError(UNAASException):
    """Raised when external service operations fail."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.EXTERNAL_SERVICE,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class APIError(ExternalServiceError):
    """Raised when API calls fail."""
    pass


class ServiceUnavailableError(ExternalServiceError):
    """Raised when external service is unavailable."""
    pass


class QuotaExceededError(ExternalServiceError):
    """Raised when service quota is exceeded."""
    pass


# System Exceptions
class SystemError(UNAASException):
    """Raised when system-level errors occur."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.HIGH,
            **kwargs
        )


class ResourceExhaustionError(SystemError):
    """Raised when system resources are exhausted."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message,
            severity=ErrorSeverity.CRITICAL,
            **kwargs
        )


class PermissionError(SystemError):
    """Raised when permission is denied."""
    pass


class FileSystemError(SystemError):
    """Raised when file system operations fail."""
    pass


# Recovery Strategies
class RecoveryStrategy:
    """Base class for error recovery strategies."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    def can_recover(self, exception: UNAASException) -> bool:
        """Check if this strategy can recover from the given exception."""
        raise NotImplementedError
    
    def recover(self, exception: UNAASException) -> bool:
        """Attempt to recover from the given exception."""
        raise NotImplementedError


class RetryStrategy(RecoveryStrategy):
    """Recovery strategy that retries the operation."""
    
    def __init__(self, max_retries: int = 3, delay: float = 1.0):
        super().__init__(
            "retry",
            f"Retry operation up to {max_retries} times with {delay}s delay"
        )
        self.max_retries = max_retries
        self.delay = delay
    
    def can_recover(self, exception: UNAASException) -> bool:
        """Check if retry is appropriate for this exception."""
        recoverable_categories = [
            ErrorCategory.NETWORK,
            ErrorCategory.EXTERNAL_SERVICE,
        ]
        return exception.category in recoverable_categories


class FallbackStrategy(RecoveryStrategy):
    """Recovery strategy that uses fallback options."""
    
    def __init__(self, fallback_options: List[str]):
        super().__init__(
            "fallback",
            f"Use fallback options: {', '.join(fallback_options)}"
        )
        self.fallback_options = fallback_options
    
    def can_recover(self, exception: UNAASException) -> bool:
        """Check if fallback is available for this exception."""
        return len(self.fallback_options) > 0


class GracefulDegradationStrategy(RecoveryStrategy):
    """Recovery strategy that provides degraded functionality."""
    
    def __init__(self, degraded_mode: str):
        super().__init__(
            "graceful_degradation",
            f"Continue with degraded functionality: {degraded_mode}"
        )
        self.degraded_mode = degraded_mode
    
    def can_recover(self, exception: UNAASException) -> bool:
        """Check if graceful degradation is possible."""
        return exception.severity in [ErrorSeverity.LOW, ErrorSeverity.MEDIUM]


# Exception Registry
class ExceptionRegistry:
    """Registry for managing exception types and recovery strategies."""
    
    def __init__(self):
        self._exception_types: Dict[str, type] = {}
        self._recovery_strategies: Dict[str, List[RecoveryStrategy]] = {}
        self._register_builtin_exceptions()
    
    def _register_builtin_exceptions(self):
        """Register built-in exception types."""
        builtin_exceptions = [
            UNAASException,
            ConfigurationError,
            InvalidConfigurationError,
            MissingConfigurationError,
            AuthenticationError,
            AuthorizationError,
            InvalidTokenError,
            ExpiredTokenError,
            ValidationError,
            InvalidInputError,
            SchemaValidationError,
            NetworkError,
            ConnectionError,
            TimeoutError,
            RateLimitError,
            DatabaseError,
            DatabaseConnectionError,
            DatabaseQueryError,
            DatabaseIntegrityError,
            MemoryError,
            MemoryStorageError,
            MemoryRetrievalError,
            MemoryCorruptionError,
            AgentError,
            AgentNotFoundError,
            AgentBusyError,
            AgentTimeoutError,
            TaskExecutionError,
            TaskValidationError,
            SkillNotFoundError,
            CommunicationError,
            MessageDeliveryError,
            MessageFormatError,
            ChannelError,
            ExternalServiceError,
            APIError,
            ServiceUnavailableError,
            QuotaExceededError,
            SystemError,
            ResourceExhaustionError,
            PermissionError,
            FileSystemError,
        ]
        
        for exc_type in builtin_exceptions:
            self.register_exception(exc_type)
    
    def register_exception(self, exception_type: type):
        """Register an exception type."""
        self._exception_types[exception_type.__name__] = exception_type
    
    def register_recovery_strategy(
        self, 
        exception_type: str, 
        strategy: RecoveryStrategy
    ):
        """Register a recovery strategy for an exception type."""
        if exception_type not in self._recovery_strategies:
            self._recovery_strategies[exception_type] = []
        self._recovery_strategies[exception_type].append(strategy)
    
    def get_exception_type(self, name: str) -> Optional[type]:
        """Get exception type by name."""
        return self._exception_types.get(name)
    
    def get_recovery_strategies(
        self, 
        exception: UNAASException
    ) -> List[RecoveryStrategy]:
        """Get recovery strategies for an exception."""
        strategies = []
        
        # Get strategies for specific exception type
        exc_type_name = exception.__class__.__name__
        if exc_type_name in self._recovery_strategies:
            strategies.extend(self._recovery_strategies[exc_type_name])
        
        # Get strategies for base exception type
        if exc_type_name != "UNAASException":
            if "UNAASException" in self._recovery_strategies:
                strategies.extend(self._recovery_strategies["UNAASException"])
        
        # Filter strategies that can handle this exception
        return [s for s in strategies if s.can_recover(exception)]


# Global exception registry
exception_registry = ExceptionRegistry()


def get_exception_registry() -> ExceptionRegistry:
    """Get global exception registry."""
    return exception_registry

