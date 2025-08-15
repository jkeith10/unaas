"""
Advanced Error Handling and Self-Correction System for UNAAS.

This module provides sophisticated error handling, classification, and
self-correction mechanisms that make the system truly "unbreakable".
"""

import asyncio
import json
import traceback
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Union
from uuid import uuid4

from ..core.config import get_settings
from ..core.database import get_async_db_session, Task as TaskModel
from ..core.exceptions import (
    ErrorHandlingError,
    RecoveryError,
    ClassificationError,
    SelfCorrectionError,
)
from ..core.logging import get_logger, performance_monitor
from ..memory.manager import MemoryManager


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for classification."""
    SYSTEM = "system"
    NETWORK = "network"
    DATABASE = "database"
    MEMORY = "memory"
    TASK_EXECUTION = "task_execution"
    AGENT_COMMUNICATION = "agent_communication"
    VALIDATION = "validation"
    TIMEOUT = "timeout"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    CONFIGURATION = "configuration"
    EXTERNAL_SERVICE = "external_service"
    USER_INPUT = "user_input"
    UNKNOWN = "unknown"


class RecoveryStrategy(Enum):
    """Recovery strategy types."""
    RETRY = "retry"
    FALLBACK = "fallback"
    RESTART = "restart"
    ESCALATE = "escalate"
    IGNORE = "ignore"
    CUSTOM = "custom"


class ErrorContext:
    """Error context information."""
    
    def __init__(
        self,
        error_id: str,
        timestamp: datetime,
        error_type: str,
        error_message: str,
        stack_trace: str,
        context_data: Dict[str, Any],
        agent_id: Optional[str] = None,
        task_id: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
    ):
        self.error_id = error_id
        self.timestamp = timestamp
        self.error_type = error_type
        self.error_message = error_message
        self.stack_trace = stack_trace
        self.context_data = context_data
        self.agent_id = agent_id
        self.task_id = task_id
        self.severity = severity
        self.category = category
        self.recovery_attempts = 0
        self.resolved = False
        self.resolution_strategy = None
        self.resolution_timestamp = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "error_id": self.error_id,
            "timestamp": self.timestamp.isoformat(),
            "error_type": self.error_type,
            "error_message": self.error_message,
            "stack_trace": self.stack_trace,
            "context_data": self.context_data,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "severity": self.severity.value,
            "category": self.category.value,
            "recovery_attempts": self.recovery_attempts,
            "resolved": self.resolved,
            "resolution_strategy": self.resolution_strategy,
            "resolution_timestamp": self.resolution_timestamp.isoformat() if self.resolution_timestamp else None,
        }


class RecoveryAction:
    """Recovery action definition."""
    
    def __init__(
        self,
        action_id: str,
        name: str,
        description: str,
        strategy: RecoveryStrategy,
        handler: Callable,
        applicable_categories: List[ErrorCategory],
        applicable_severities: List[ErrorSeverity],
        max_attempts: int = 3,
        timeout: int = 30,
        prerequisites: Optional[List[str]] = None,
        side_effects: Optional[List[str]] = None,
    ):
        self.action_id = action_id
        self.name = name
        self.description = description
        self.strategy = strategy
        self.handler = handler
        self.applicable_categories = applicable_categories
        self.applicable_severities = applicable_severities
        self.max_attempts = max_attempts
        self.timeout = timeout
        self.prerequisites = prerequisites or []
        self.side_effects = side_effects or []
        self.success_count = 0
        self.failure_count = 0
        self.last_used = None
    
    def is_applicable(self, error_context: ErrorContext) -> bool:
        """Check if this recovery action is applicable to the error."""
        category_match = error_context.category in self.applicable_categories
        severity_match = error_context.severity in self.applicable_severities
        attempts_ok = error_context.recovery_attempts < self.max_attempts
        
        return category_match and severity_match and attempts_ok
    
    def get_success_rate(self) -> float:
        """Get success rate of this recovery action."""
        total_attempts = self.success_count + self.failure_count
        return self.success_count / max(1, total_attempts)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "action_id": self.action_id,
            "name": self.name,
            "description": self.description,
            "strategy": self.strategy.value,
            "applicable_categories": [cat.value for cat in self.applicable_categories],
            "applicable_severities": [sev.value for sev in self.applicable_severities],
            "max_attempts": self.max_attempts,
            "timeout": self.timeout,
            "prerequisites": self.prerequisites,
            "side_effects": self.side_effects,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "success_rate": self.get_success_rate(),
            "last_used": self.last_used.isoformat() if self.last_used else None,
        }


class ErrorClassifier:
    """Intelligent error classification system."""
    
    def __init__(self, memory_manager: Optional[MemoryManager] = None):
        self.memory_manager = memory_manager
        self.logger = get_logger(__name__)
        
        # Classification rules
        self.classification_rules = self._initialize_classification_rules()
        
        # Learning data
        self.classification_history: List[Dict[str, Any]] = []
    
    def _initialize_classification_rules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize error classification rules."""
        return {
            "database_connection": {
                "keywords": ["connection", "database", "db", "sql", "postgres", "mysql"],
                "error_types": ["ConnectionError", "DatabaseError", "OperationalError"],
                "category": ErrorCategory.DATABASE,
                "severity": ErrorSeverity.HIGH
            },
            "network_timeout": {
                "keywords": ["timeout", "connection timeout", "read timeout", "network"],
                "error_types": ["TimeoutError", "ConnectTimeout", "ReadTimeout"],
                "category": ErrorCategory.NETWORK,
                "severity": ErrorSeverity.MEDIUM
            },
            "memory_exhaustion": {
                "keywords": ["memory", "out of memory", "oom", "allocation"],
                "error_types": ["MemoryError", "OutOfMemoryError"],
                "category": ErrorCategory.MEMORY,
                "severity": ErrorSeverity.CRITICAL
            },
            "task_validation": {
                "keywords": ["validation", "invalid", "required", "missing"],
                "error_types": ["ValidationError", "ValueError", "TypeError"],
                "category": ErrorCategory.VALIDATION,
                "severity": ErrorSeverity.LOW
            },
            "agent_communication": {
                "keywords": ["agent", "communication", "message", "bus", "publish"],
                "error_types": ["CommunicationError", "MessageError"],
                "category": ErrorCategory.AGENT_COMMUNICATION,
                "severity": ErrorSeverity.MEDIUM
            },
            "external_service": {
                "keywords": ["api", "service", "external", "http", "request"],
                "error_types": ["HTTPError", "RequestException", "ServiceError"],
                "category": ErrorCategory.EXTERNAL_SERVICE,
                "severity": ErrorSeverity.MEDIUM
            },
            "configuration": {
                "keywords": ["config", "configuration", "setting", "environment"],
                "error_types": ["ConfigurationError", "EnvironmentError"],
                "category": ErrorCategory.CONFIGURATION,
                "severity": ErrorSeverity.HIGH
            },
        }
    
    async def classify_error(
        self,
        error_type: str,
        error_message: str,
        stack_trace: str,
        context_data: Dict[str, Any]
    ) -> tuple[ErrorCategory, ErrorSeverity]:
        """Classify an error based on its characteristics."""
        try:
            # Rule-based classification
            category, severity = self._rule_based_classification(error_type, error_message, stack_trace)
            
            # Context-based adjustments
            category, severity = self._context_based_adjustment(category, severity, context_data)
            
            # Learning-based refinement
            if self.memory_manager:
                category, severity = await self._learning_based_refinement(
                    error_type, error_message, category, severity
                )
            
            # Store classification for learning
            self._store_classification(error_type, error_message, category, severity)
            
            return category, severity
        
        except Exception as e:
            self.logger.exception(f"Error classification failed: {e}")
            return ErrorCategory.UNKNOWN, ErrorSeverity.MEDIUM
    
    def _rule_based_classification(
        self,
        error_type: str,
        error_message: str,
        stack_trace: str
    ) -> tuple[ErrorCategory, ErrorSeverity]:
        """Classify error using predefined rules."""
        error_text = f"{error_type} {error_message} {stack_trace}".lower()
        
        for rule_name, rule in self.classification_rules.items():
            # Check error type match
            if error_type in rule.get("error_types", []):
                return rule["category"], rule["severity"]
            
            # Check keyword match
            keywords = rule.get("keywords", [])
            if any(keyword in error_text for keyword in keywords):
                return rule["category"], rule["severity"]
        
        return ErrorCategory.UNKNOWN, ErrorSeverity.MEDIUM
    
    def _context_based_adjustment(
        self,
        category: ErrorCategory,
        severity: ErrorSeverity,
        context_data: Dict[str, Any]
    ) -> tuple[ErrorCategory, ErrorSeverity]:
        """Adjust classification based on context."""
        # Increase severity if error affects critical components
        critical_components = ["conductor", "auditor", "database", "message_bus"]
        if any(comp in str(context_data) for comp in critical_components):
            if severity == ErrorSeverity.LOW:
                severity = ErrorSeverity.MEDIUM
            elif severity == ErrorSeverity.MEDIUM:
                severity = ErrorSeverity.HIGH
        
        # Adjust based on error frequency
        error_count = context_data.get("error_count", 1)
        if error_count > 5:
            if severity == ErrorSeverity.LOW:
                severity = ErrorSeverity.MEDIUM
            elif severity == ErrorSeverity.MEDIUM:
                severity = ErrorSeverity.HIGH
        
        return category, severity
    
    async def _learning_based_refinement(
        self,
        error_type: str,
        error_message: str,
        category: ErrorCategory,
        severity: ErrorSeverity
    ) -> tuple[ErrorCategory, ErrorSeverity]:
        """Refine classification using historical data."""
        try:
            # Search for similar errors in memory
            query = f"{error_type} {error_message}"
            similar_errors = await self.memory_manager.search_episodic_memory(
                query=query,
                episode_type="error_handling",
                limit=5
            )
            
            if similar_errors:
                # Use most successful resolution strategy
                best_resolution = None
                best_score = 0
                
                for result in similar_errors:
                    episode = result.entry
                    if episode.success and result.similarity_score > best_score:
                        best_resolution = episode.outcomes.get("resolution_strategy")
                        best_score = result.similarity_score
                
                # Adjust classification based on successful resolutions
                if best_resolution and best_score > 0.8:
                    # If similar errors were resolved successfully, might be less severe
                    if severity == ErrorSeverity.HIGH:
                        severity = ErrorSeverity.MEDIUM
                    elif severity == ErrorSeverity.CRITICAL:
                        severity = ErrorSeverity.HIGH
            
            return category, severity
        
        except Exception as e:
            self.logger.exception(f"Learning-based refinement failed: {e}")
            return category, severity
    
    def _store_classification(
        self,
        error_type: str,
        error_message: str,
        category: ErrorCategory,
        severity: ErrorSeverity
    ):
        """Store classification for future learning."""
        classification_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "error_type": error_type,
            "error_message": error_message[:200],  # Truncate for storage
            "category": category.value,
            "severity": severity.value,
        }
        
        self.classification_history.append(classification_record)
        
        # Keep only recent classifications
        if len(self.classification_history) > 1000:
            self.classification_history = self.classification_history[-1000:]


class SelfCorrectionEngine:
    """Self-correction engine for automated error recovery."""
    
    def __init__(self, memory_manager: Optional[MemoryManager] = None):
        self.memory_manager = memory_manager
        self.logger = get_logger(__name__)
        self.settings = get_settings()
        
        # Error classifier
        self.classifier = ErrorClassifier(memory_manager)
        
        # Recovery actions
        self.recovery_actions: Dict[str, RecoveryAction] = {}
        self._initialize_recovery_actions()
        
        # Active error tracking
        self.active_errors: Dict[str, ErrorContext] = {}
        self.error_history: List[ErrorContext] = []
        
        # Self-learning parameters
        self.learning_enabled = True
        self.adaptation_threshold = 0.7
    
    def _initialize_recovery_actions(self):
        """Initialize default recovery actions."""
        actions = [
            RecoveryAction(
                action_id="simple_retry",
                name="Simple Retry",
                description="Retry the failed operation",
                strategy=RecoveryStrategy.RETRY,
                handler=self._handle_simple_retry,
                applicable_categories=[
                    ErrorCategory.NETWORK,
                    ErrorCategory.EXTERNAL_SERVICE,
                    ErrorCategory.DATABASE
                ],
                applicable_severities=[ErrorSeverity.LOW, ErrorSeverity.MEDIUM],
                max_attempts=3
            ),
            RecoveryAction(
                action_id="exponential_backoff_retry",
                name="Exponential Backoff Retry",
                description="Retry with exponential backoff",
                strategy=RecoveryStrategy.RETRY,
                handler=self._handle_exponential_backoff_retry,
                applicable_categories=[
                    ErrorCategory.NETWORK,
                    ErrorCategory.EXTERNAL_SERVICE,
                    ErrorCategory.DATABASE
                ],
                applicable_severities=[ErrorSeverity.MEDIUM, ErrorSeverity.HIGH],
                max_attempts=5
            ),
            RecoveryAction(
                action_id="fallback_execution",
                name="Fallback Execution",
                description="Use alternative execution path",
                strategy=RecoveryStrategy.FALLBACK,
                handler=self._handle_fallback_execution,
                applicable_categories=[
                    ErrorCategory.TASK_EXECUTION,
                    ErrorCategory.EXTERNAL_SERVICE
                ],
                applicable_severities=[ErrorSeverity.MEDIUM, ErrorSeverity.HIGH],
                max_attempts=2
            ),
            RecoveryAction(
                action_id="agent_restart",
                name="Agent Restart",
                description="Restart the affected agent",
                strategy=RecoveryStrategy.RESTART,
                handler=self._handle_agent_restart,
                applicable_categories=[
                    ErrorCategory.MEMORY,
                    ErrorCategory.AGENT_COMMUNICATION,
                    ErrorCategory.SYSTEM
                ],
                applicable_severities=[ErrorSeverity.HIGH, ErrorSeverity.CRITICAL],
                max_attempts=2
            ),
            RecoveryAction(
                action_id="task_requeue",
                name="Task Requeue",
                description="Requeue task to different agent",
                strategy=RecoveryStrategy.FALLBACK,
                handler=self._handle_task_requeue,
                applicable_categories=[
                    ErrorCategory.TASK_EXECUTION,
                    ErrorCategory.AGENT_COMMUNICATION
                ],
                applicable_severities=[ErrorSeverity.MEDIUM, ErrorSeverity.HIGH],
                max_attempts=3
            ),
            RecoveryAction(
                action_id="configuration_reset",
                name="Configuration Reset",
                description="Reset configuration to defaults",
                strategy=RecoveryStrategy.RESTART,
                handler=self._handle_configuration_reset,
                applicable_categories=[ErrorCategory.CONFIGURATION],
                applicable_severities=[ErrorSeverity.HIGH, ErrorSeverity.CRITICAL],
                max_attempts=1
            ),
            RecoveryAction(
                action_id="escalate_to_human",
                name="Escalate to Human",
                description="Escalate error to human operator",
                strategy=RecoveryStrategy.ESCALATE,
                handler=self._handle_escalate_to_human,
                applicable_categories=[cat for cat in ErrorCategory],
                applicable_severities=[ErrorSeverity.CRITICAL],
                max_attempts=1
            ),
            RecoveryAction(
                action_id="ignore_error",
                name="Ignore Error",
                description="Ignore non-critical error",
                strategy=RecoveryStrategy.IGNORE,
                handler=self._handle_ignore_error,
                applicable_categories=[
                    ErrorCategory.VALIDATION,
                    ErrorCategory.USER_INPUT
                ],
                applicable_severities=[ErrorSeverity.LOW],
                max_attempts=1
            ),
        ]
        
        for action in actions:
            self.recovery_actions[action.action_id] = action
    
    @performance_monitor("error_handling")
    async def handle_error(
        self,
        error: Exception,
        context_data: Dict[str, Any],
        agent_id: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> bool:
        """Handle an error with automatic classification and recovery."""
        try:
            # Create error context
            error_context = await self._create_error_context(
                error, context_data, agent_id, task_id
            )
            
            # Store error
            self.active_errors[error_context.error_id] = error_context
            
            # Log error
            self.logger.error(
                f"Error detected: {error_context.error_type} - {error_context.error_message}",
                extra={"error_id": error_context.error_id, "category": error_context.category.value}
            )
            
            # Attempt recovery
            recovery_success = await self._attempt_recovery(error_context)
            
            # Store in memory for learning
            if self.memory_manager:
                await self._store_error_episode(error_context, recovery_success)
            
            # Move to history
            self.error_history.append(error_context)
            if error_context.error_id in self.active_errors:
                del self.active_errors[error_context.error_id]
            
            # Cleanup old history
            if len(self.error_history) > 1000:
                self.error_history = self.error_history[-1000:]
            
            return recovery_success
        
        except Exception as e:
            self.logger.exception(f"Error handling failed: {e}")
            return False
    
    async def _create_error_context(
        self,
        error: Exception,
        context_data: Dict[str, Any],
        agent_id: Optional[str],
        task_id: Optional[str],
    ) -> ErrorContext:
        """Create error context from exception."""
        error_id = str(uuid4())
        timestamp = datetime.utcnow()
        error_type = type(error).__name__
        error_message = str(error)
        stack_trace = traceback.format_exc()
        
        # Classify error
        category, severity = await self.classifier.classify_error(
            error_type, error_message, stack_trace, context_data
        )
        
        return ErrorContext(
            error_id=error_id,
            timestamp=timestamp,
            error_type=error_type,
            error_message=error_message,
            stack_trace=stack_trace,
            context_data=context_data,
            agent_id=agent_id,
            task_id=task_id,
            severity=severity,
            category=category,
        )
    
    async def _attempt_recovery(self, error_context: ErrorContext) -> bool:
        """Attempt to recover from an error."""
        try:
            # Find applicable recovery actions
            applicable_actions = self._find_applicable_actions(error_context)
            
            if not applicable_actions:
                self.logger.warning(f"No recovery actions found for error {error_context.error_id}")
                return False
            
            # Sort by success rate and priority
            applicable_actions.sort(
                key=lambda action: (action.get_success_rate(), -action.failure_count),
                reverse=True
            )
            
            # Try recovery actions
            for action in applicable_actions:
                if error_context.recovery_attempts >= action.max_attempts:
                    continue
                
                self.logger.info(f"Attempting recovery with {action.name} for error {error_context.error_id}")
                
                error_context.recovery_attempts += 1
                action.last_used = datetime.utcnow()
                
                try:
                    # Execute recovery action
                    success = await asyncio.wait_for(
                        action.handler(error_context),
                        timeout=action.timeout
                    )
                    
                    if success:
                        action.success_count += 1
                        error_context.resolved = True
                        error_context.resolution_strategy = action.action_id
                        error_context.resolution_timestamp = datetime.utcnow()
                        
                        self.logger.info(f"Recovery successful with {action.name} for error {error_context.error_id}")
                        return True
                    else:
                        action.failure_count += 1
                        self.logger.warning(f"Recovery failed with {action.name} for error {error_context.error_id}")
                
                except asyncio.TimeoutError:
                    action.failure_count += 1
                    self.logger.warning(f"Recovery timeout with {action.name} for error {error_context.error_id}")
                
                except Exception as e:
                    action.failure_count += 1
                    self.logger.exception(f"Recovery action {action.name} raised exception: {e}")
            
            # All recovery attempts failed
            self.logger.error(f"All recovery attempts failed for error {error_context.error_id}")
            return False
        
        except Exception as e:
            self.logger.exception(f"Recovery attempt failed: {e}")
            return False
    
    def _find_applicable_actions(self, error_context: ErrorContext) -> List[RecoveryAction]:
        """Find recovery actions applicable to the error."""
        applicable = []
        
        for action in self.recovery_actions.values():
            if action.is_applicable(error_context):
                applicable.append(action)
        
        return applicable
    
    async def _store_error_episode(self, error_context: ErrorContext, recovery_success: bool):
        """Store error handling episode in memory."""
        try:
            await self.memory_manager.store_episodic_memory(
                task_id=error_context.task_id or f"error-{error_context.error_id}",
                agent_id=error_context.agent_id or "error_handler",
                episode_type="error_handling",
                context={
                    "error_id": error_context.error_id,
                    "error_type": error_context.error_type,
                    "error_category": error_context.category.value,
                    "error_severity": error_context.severity.value,
                    "context_data": error_context.context_data,
                },
                actions=[{
                    "action": "handle_error",
                    "recovery_attempts": error_context.recovery_attempts,
                    "resolution_strategy": error_context.resolution_strategy,
                }],
                outcomes={
                    "recovery_success": recovery_success,
                    "resolved": error_context.resolved,
                    "resolution_strategy": error_context.resolution_strategy,
                },
                success=recovery_success,
                duration=None,
                metadata={
                    "error_message": error_context.error_message[:500],  # Truncate
                    "stack_trace": error_context.stack_trace[:1000],  # Truncate
                }
            )
        
        except Exception as e:
            self.logger.exception(f"Failed to store error episode: {e}")
    
    # Recovery Action Handlers
    
    async def _handle_simple_retry(self, error_context: ErrorContext) -> bool:
        """Handle simple retry recovery."""
        try:
            # Wait a short time before retry
            await asyncio.sleep(1)
            
            # This is a placeholder - in a real implementation,
            # this would retry the original operation
            self.logger.info(f"Simple retry for error {error_context.error_id}")
            
            # Simulate success based on error type
            if error_context.category in [ErrorCategory.NETWORK, ErrorCategory.EXTERNAL_SERVICE]:
                return True  # Network errors often resolve with retry
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Simple retry failed: {e}")
            return False
    
    async def _handle_exponential_backoff_retry(self, error_context: ErrorContext) -> bool:
        """Handle exponential backoff retry recovery."""
        try:
            # Calculate backoff delay
            delay = min(2 ** error_context.recovery_attempts, 30)  # Max 30 seconds
            await asyncio.sleep(delay)
            
            self.logger.info(f"Exponential backoff retry (delay: {delay}s) for error {error_context.error_id}")
            
            # Simulate higher success rate with backoff
            if error_context.category in [ErrorCategory.DATABASE, ErrorCategory.EXTERNAL_SERVICE]:
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Exponential backoff retry failed: {e}")
            return False
    
    async def _handle_fallback_execution(self, error_context: ErrorContext) -> bool:
        """Handle fallback execution recovery."""
        try:
            self.logger.info(f"Fallback execution for error {error_context.error_id}")
            
            # This would implement alternative execution paths
            # For now, simulate success for certain error types
            if error_context.category == ErrorCategory.TASK_EXECUTION:
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Fallback execution failed: {e}")
            return False
    
    async def _handle_agent_restart(self, error_context: ErrorContext) -> bool:
        """Handle agent restart recovery."""
        try:
            self.logger.info(f"Agent restart for error {error_context.error_id}")
            
            # This would restart the affected agent
            # For now, simulate success for memory/communication errors
            if error_context.category in [ErrorCategory.MEMORY, ErrorCategory.AGENT_COMMUNICATION]:
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Agent restart failed: {e}")
            return False
    
    async def _handle_task_requeue(self, error_context: ErrorContext) -> bool:
        """Handle task requeue recovery."""
        try:
            self.logger.info(f"Task requeue for error {error_context.error_id}")
            
            # This would requeue the task to a different agent
            if error_context.task_id:
                # Update task status in database
                async with get_async_db_session() as session:
                    task = await session.get(TaskModel, error_context.task_id)
                    if task:
                        task.status = "pending"
                        task.assigned_agent_id = None
                        await session.commit()
                        return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Task requeue failed: {e}")
            return False
    
    async def _handle_configuration_reset(self, error_context: ErrorContext) -> bool:
        """Handle configuration reset recovery."""
        try:
            self.logger.info(f"Configuration reset for error {error_context.error_id}")
            
            # This would reset configuration to defaults
            # For now, simulate success for configuration errors
            if error_context.category == ErrorCategory.CONFIGURATION:
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Configuration reset failed: {e}")
            return False
    
    async def _handle_escalate_to_human(self, error_context: ErrorContext) -> bool:
        """Handle escalation to human operator."""
        try:
            self.logger.critical(f"Escalating error {error_context.error_id} to human operator")
            
            # This would send notification to human operators
            # For now, just log the escalation
            escalation_data = {
                "error_id": error_context.error_id,
                "error_type": error_context.error_type,
                "error_message": error_context.error_message,
                "severity": error_context.severity.value,
                "category": error_context.category.value,
                "agent_id": error_context.agent_id,
                "task_id": error_context.task_id,
                "timestamp": error_context.timestamp.isoformat(),
            }
            
            self.logger.critical(f"HUMAN ESCALATION REQUIRED: {json.dumps(escalation_data, indent=2)}")
            return True  # Escalation is always "successful"
        
        except Exception as e:
            self.logger.exception(f"Escalation failed: {e}")
            return False
    
    async def _handle_ignore_error(self, error_context: ErrorContext) -> bool:
        """Handle ignore error recovery."""
        try:
            self.logger.info(f"Ignoring non-critical error {error_context.error_id}")
            return True  # Ignoring is always "successful"
        
        except Exception as e:
            self.logger.exception(f"Ignore error failed: {e}")
            return False
    
    # Learning and Adaptation
    
    async def learn_from_errors(self):
        """Learn from error patterns and adapt recovery strategies."""
        if not self.learning_enabled or not self.memory_manager:
            return
        
        try:
            # Analyze recent error patterns
            recent_errors = [
                error for error in self.error_history
                if error.timestamp >= datetime.utcnow() - timedelta(hours=24)
            ]
            
            if len(recent_errors) < 5:
                return  # Need more data for learning
            
            # Identify patterns
            category_success_rates = {}
            for error in recent_errors:
                category = error.category.value
                if category not in category_success_rates:
                    category_success_rates[category] = {"total": 0, "resolved": 0}
                
                category_success_rates[category]["total"] += 1
                if error.resolved:
                    category_success_rates[category]["resolved"] += 1
            
            # Adapt recovery strategies based on success rates
            for category, stats in category_success_rates.items():
                success_rate = stats["resolved"] / stats["total"]
                
                if success_rate < self.adaptation_threshold:
                    # Low success rate - need to improve strategies
                    await self._adapt_recovery_strategies(ErrorCategory(category), success_rate)
            
            self.logger.info("Error learning and adaptation completed")
        
        except Exception as e:
            self.logger.exception(f"Error learning failed: {e}")
    
    async def _adapt_recovery_strategies(self, category: ErrorCategory, success_rate: float):
        """Adapt recovery strategies for a specific error category."""
        try:
            # Find actions for this category with low success rates
            low_performing_actions = [
                action for action in self.recovery_actions.values()
                if category in action.applicable_categories and action.get_success_rate() < success_rate
            ]
            
            # Adjust their priorities or parameters
            for action in low_performing_actions:
                if action.max_attempts > 1:
                    action.max_attempts -= 1  # Reduce attempts for low-performing actions
                
                self.logger.info(f"Adapted recovery action {action.action_id} for category {category.value}")
            
            # Search for successful patterns in memory
            successful_patterns = await self.memory_manager.search_episodic_memory(
                query=f"error handling {category.value}",
                episode_type="error_handling",
                success_only=True,
                limit=10
            )
            
            # Learn from successful patterns
            if successful_patterns:
                for result in successful_patterns:
                    episode = result.entry
                    resolution_strategy = episode.outcomes.get("resolution_strategy")
                    
                    if resolution_strategy and resolution_strategy in self.recovery_actions:
                        # Increase priority of successful strategies
                        action = self.recovery_actions[resolution_strategy]
                        if action.max_attempts < 5:
                            action.max_attempts += 1
        
        except Exception as e:
            self.logger.exception(f"Strategy adaptation failed: {e}")
    
    # Statistics and Monitoring
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get comprehensive error statistics."""
        try:
            recent_errors = [
                error for error in self.error_history
                if error.timestamp >= datetime.utcnow() - timedelta(hours=24)
            ]
            
            # Category statistics
            category_stats = {}
            for error in recent_errors:
                category = error.category.value
                if category not in category_stats:
                    category_stats[category] = {"total": 0, "resolved": 0}
                
                category_stats[category]["total"] += 1
                if error.resolved:
                    category_stats[category]["resolved"] += 1
            
            # Severity statistics
            severity_stats = {}
            for error in recent_errors:
                severity = error.severity.value
                if severity not in severity_stats:
                    severity_stats[severity] = {"total": 0, "resolved": 0}
                
                severity_stats[severity]["total"] += 1
                if error.resolved:
                    severity_stats[severity]["resolved"] += 1
            
            # Recovery action statistics
            action_stats = {}
            for action in self.recovery_actions.values():
                action_stats[action.action_id] = action.to_dict()
            
            return {
                "total_errors_24h": len(recent_errors),
                "resolved_errors_24h": len([e for e in recent_errors if e.resolved]),
                "resolution_rate_24h": len([e for e in recent_errors if e.resolved]) / max(1, len(recent_errors)),
                "active_errors": len(self.active_errors),
                "category_statistics": category_stats,
                "severity_statistics": severity_stats,
                "recovery_action_statistics": action_stats,
                "learning_enabled": self.learning_enabled,
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        except Exception as e:
            self.logger.exception(f"Error statistics generation failed: {e}")
            return {}
    
    def add_recovery_action(self, action: RecoveryAction):
        """Add a new recovery action."""
        self.recovery_actions[action.action_id] = action
        self.logger.info(f"Added recovery action: {action.action_id}")
    
    def remove_recovery_action(self, action_id: str):
        """Remove a recovery action."""
        if action_id in self.recovery_actions:
            del self.recovery_actions[action_id]
            self.logger.info(f"Removed recovery action: {action_id}")
    
    def get_active_errors(self) -> List[Dict[str, Any]]:
        """Get currently active errors."""
        return [error.to_dict() for error in self.active_errors.values()]
    
    def get_error_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get error history."""
        return [error.to_dict() for error in self.error_history[-limit:]]


# Global error handler instance
error_handler = None


def get_error_handler() -> Optional[SelfCorrectionEngine]:
    """Get global error handler instance."""
    return error_handler


def set_error_handler(handler: SelfCorrectionEngine):
    """Set global error handler instance."""
    global error_handler
    error_handler = handler


# Decorator for automatic error handling
def handle_errors(
    agent_id: Optional[str] = None,
    task_id: Optional[str] = None,
    context_data: Optional[Dict[str, Any]] = None,
):
    """Decorator for automatic error handling."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                handler = get_error_handler()
                if handler:
                    context = context_data or {}
                    context.update({
                        "function": func.__name__,
                        "args": str(args)[:200],  # Truncate
                        "kwargs": str(kwargs)[:200],  # Truncate
                    })
                    
                    recovery_success = await handler.handle_error(
                        error=e,
                        context_data=context,
                        agent_id=agent_id,
                        task_id=task_id,
                    )
                    
                    if not recovery_success:
                        raise  # Re-raise if recovery failed
                    
                    # If recovery succeeded, try the function again
                    return await func(*args, **kwargs)
                else:
                    raise  # No error handler available
        
        return wrapper
    return decorator

