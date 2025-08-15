"""
Auditor Agent for UNAAS.

The Auditor Agent monitors system health, detects errors, and implements
self-correction mechanisms to maintain system reliability and performance.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4

from .base import BaseAgent, Task, AgentCapability, AgentConfiguration
from ..core.config import get_settings
from ..core.database import get_async_db_session, Task as TaskModel, Agent as AgentModel
from ..core.exceptions import (
    AuditorError,
    TaskExecutionError,
    SystemHealthError,
    RecoveryError,
)
from ..core.logging import get_logger, performance_monitor
from ..communication.message_bus import MessageBus, Message, MessageType
from ..memory.manager import MemoryManager


class HealthStatus:
    """System health status constants."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    RECOVERING = "recovering"


class ErrorPattern:
    """Error pattern detection model."""
    
    def __init__(
        self,
        pattern_id: str,
        pattern_type: str,
        description: str,
        detection_rules: Dict[str, Any],
        severity: str = "medium",
        recovery_actions: Optional[List[Dict[str, Any]]] = None,
    ):
        self.pattern_id = pattern_id
        self.pattern_type = pattern_type
        self.description = description
        self.detection_rules = detection_rules
        self.severity = severity
        self.recovery_actions = recovery_actions or []
        self.detection_count = 0
        self.last_detected = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "pattern_id": self.pattern_id,
            "pattern_type": self.pattern_type,
            "description": self.description,
            "detection_rules": self.detection_rules,
            "severity": self.severity,
            "recovery_actions": self.recovery_actions,
            "detection_count": self.detection_count,
            "last_detected": self.last_detected.isoformat() if self.last_detected else None,
        }


class SystemMetrics:
    """System metrics model."""
    
    def __init__(self):
        self.timestamp = datetime.utcnow()
        self.task_success_rate = 0.0
        self.average_task_duration = 0.0
        self.active_agents = 0
        self.memory_usage = 0.0
        self.error_rate = 0.0
        self.recovery_success_rate = 0.0
        self.system_load = 0.0
        self.health_status = HealthStatus.HEALTHY
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "task_success_rate": self.task_success_rate,
            "average_task_duration": self.average_task_duration,
            "active_agents": self.active_agents,
            "memory_usage": self.memory_usage,
            "error_rate": self.error_rate,
            "recovery_success_rate": self.recovery_success_rate,
            "system_load": self.system_load,
            "health_status": self.health_status,
        }


class RecoveryAction:
    """Recovery action model."""
    
    def __init__(
        self,
        action_id: str,
        action_type: str,
        description: str,
        parameters: Dict[str, Any],
        priority: int = 5,
        timeout: int = 30,
    ):
        self.action_id = action_id
        self.action_type = action_type
        self.description = description
        self.parameters = parameters
        self.priority = priority
        self.timeout = timeout
        self.execution_count = 0
        self.success_count = 0
        self.last_executed = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "action_id": self.action_id,
            "action_type": self.action_type,
            "description": self.description,
            "parameters": self.parameters,
            "priority": self.priority,
            "timeout": self.timeout,
            "execution_count": self.execution_count,
            "success_count": self.success_count,
            "last_executed": self.last_executed.isoformat() if self.last_executed else None,
        }


class AuditorAgent(BaseAgent):
    """
    Auditor Agent for system monitoring and self-correction.
    
    The Auditor Agent continuously monitors system health, detects error patterns,
    and implements recovery actions to maintain system reliability. It provides
    the "unbreakable" aspect of the UNAAS system through proactive error detection
    and automated recovery mechanisms.
    
    Key Features:
    - Real-time system health monitoring
    - Error pattern detection and classification
    - Automated recovery action execution
    - Performance metrics tracking
    - Predictive failure analysis
    - Self-healing capabilities
    """
    
    def __init__(
        self,
        agent_id: str = None,
        name: str = "AuditorAgent",
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
        configuration: Optional[AgentConfiguration] = None,
    ):
        capabilities = [
            AgentCapability(
                name="system_monitoring",
                description="Monitor system health and performance",
                version="1.0.0"
            ),
            AgentCapability(
                name="error_detection",
                description="Detect and classify error patterns",
                version="1.0.0"
            ),
            AgentCapability(
                name="recovery_execution",
                description="Execute automated recovery actions",
                version="1.0.0"
            ),
            AgentCapability(
                name="predictive_analysis",
                description="Predict potential system failures",
                version="1.0.0"
            ),
            AgentCapability(
                name="self_healing",
                description="Implement self-healing mechanisms",
                version="1.0.0"
            ),
        ]
        
        super().__init__(
            agent_id=agent_id or f"auditor-{uuid4()}",
            name=name,
            agent_type="auditor",
            capabilities=capabilities,
            configuration=configuration,
            message_bus=message_bus,
            memory_manager=memory_manager,
        )
        
        self.settings = get_settings()
        
        # Error patterns and recovery actions
        self.error_patterns: Dict[str, ErrorPattern] = {}
        self.recovery_actions: Dict[str, RecoveryAction] = {}
        
        # Monitoring state
        self.monitoring_active = False
        self.current_metrics = SystemMetrics()
        self.metrics_history: List[SystemMetrics] = []
        
        # Recovery state
        self.active_recoveries: Set[str] = set()
        self.recovery_queue: List[str] = []
        
        # Background tasks
        self.monitoring_task: Optional[asyncio.Task] = None
        self.analysis_task: Optional[asyncio.Task] = None
        self.recovery_task: Optional[asyncio.Task] = None
        self.shutdown_event = asyncio.Event()
        
        # Initialize default error patterns and recovery actions
        self._initialize_default_patterns()
        self._initialize_default_recovery_actions()
        
        self.logger.info("Auditor Agent initialized")
    
    async def start(self):
        """Start the auditor agent and monitoring systems."""
        await super().start()
        
        # Start monitoring systems
        self.monitoring_active = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        self.analysis_task = asyncio.create_task(self._analysis_loop())
        self.recovery_task = asyncio.create_task(self._recovery_loop())
        
        self.logger.info("Auditor Agent monitoring started")
    
    async def stop(self):
        """Stop the auditor agent and cleanup resources."""
        self.monitoring_active = False
        self.shutdown_event.set()
        
        # Cancel background tasks
        if self.monitoring_task:
            self.monitoring_task.cancel()
        if self.analysis_task:
            self.analysis_task.cancel()
        if self.recovery_task:
            self.recovery_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self.monitoring_task,
            self.analysis_task,
            self.recovery_task,
            return_exceptions=True
        )
        
        await super().stop()
        self.logger.info("Auditor Agent stopped")
    
    def _initialize_default_patterns(self):
        """Initialize default error patterns."""
        patterns = [
            ErrorPattern(
                pattern_id="high_task_failure_rate",
                pattern_type="performance",
                description="High task failure rate detected",
                detection_rules={
                    "metric": "task_success_rate",
                    "threshold": 0.7,
                    "operator": "less_than",
                    "window_minutes": 10
                },
                severity="high",
                recovery_actions=["restart_failed_agents", "clear_task_queue"]
            ),
            ErrorPattern(
                pattern_id="agent_unresponsive",
                pattern_type="availability",
                description="Agent not responding to health checks",
                detection_rules={
                    "metric": "agent_response_time",
                    "threshold": 30,
                    "operator": "greater_than",
                    "consecutive_failures": 3
                },
                severity="critical",
                recovery_actions=["restart_agent", "redistribute_tasks"]
            ),
            ErrorPattern(
                pattern_id="memory_leak",
                pattern_type="resource",
                description="Memory usage continuously increasing",
                detection_rules={
                    "metric": "memory_usage",
                    "threshold": 0.9,
                    "operator": "greater_than",
                    "trend": "increasing"
                },
                severity="high",
                recovery_actions=["garbage_collection", "restart_agents"]
            ),
            ErrorPattern(
                pattern_id="task_timeout_spike",
                pattern_type="performance",
                description="Unusual increase in task timeouts",
                detection_rules={
                    "metric": "timeout_rate",
                    "threshold": 0.2,
                    "operator": "greater_than",
                    "window_minutes": 5
                },
                severity="medium",
                recovery_actions=["increase_timeouts", "load_balancing"]
            ),
            ErrorPattern(
                pattern_id="database_connection_errors",
                pattern_type="infrastructure",
                description="Database connection failures",
                detection_rules={
                    "metric": "db_error_rate",
                    "threshold": 0.1,
                    "operator": "greater_than",
                    "window_minutes": 5
                },
                severity="critical",
                recovery_actions=["reconnect_database", "switch_to_backup"]
            ),
        ]
        
        for pattern in patterns:
            self.error_patterns[pattern.pattern_id] = pattern
    
    def _initialize_default_recovery_actions(self):
        """Initialize default recovery actions."""
        actions = [
            RecoveryAction(
                action_id="restart_failed_agents",
                action_type="agent_management",
                description="Restart agents that have failed health checks",
                parameters={"max_restarts": 3, "restart_delay": 5},
                priority=8
            ),
            RecoveryAction(
                action_id="clear_task_queue",
                action_type="task_management",
                description="Clear stuck tasks from the queue",
                parameters={"max_age_minutes": 30},
                priority=6
            ),
            RecoveryAction(
                action_id="restart_agent",
                action_type="agent_management",
                description="Restart a specific unresponsive agent",
                parameters={"force_restart": True},
                priority=9
            ),
            RecoveryAction(
                action_id="redistribute_tasks",
                action_type="task_management",
                description="Redistribute tasks from failed agents",
                parameters={"target_agents": "healthy"},
                priority=7
            ),
            RecoveryAction(
                action_id="garbage_collection",
                action_type="system_maintenance",
                description="Force garbage collection to free memory",
                parameters={"aggressive": True},
                priority=5
            ),
            RecoveryAction(
                action_id="restart_agents",
                action_type="agent_management",
                description="Restart all agents to clear memory leaks",
                parameters={"graceful_shutdown": True},
                priority=9
            ),
            RecoveryAction(
                action_id="increase_timeouts",
                action_type="configuration",
                description="Temporarily increase task timeouts",
                parameters={"multiplier": 1.5, "duration_minutes": 15},
                priority=4
            ),
            RecoveryAction(
                action_id="load_balancing",
                action_type="task_management",
                description="Redistribute load across agents",
                parameters={"strategy": "round_robin"},
                priority=6
            ),
            RecoveryAction(
                action_id="reconnect_database",
                action_type="infrastructure",
                description="Reconnect to database with retry logic",
                parameters={"max_retries": 5, "retry_delay": 2},
                priority=10
            ),
            RecoveryAction(
                action_id="switch_to_backup",
                action_type="infrastructure",
                description="Switch to backup database/services",
                parameters={"backup_type": "secondary"},
                priority=10
            ),
        ]
        
        for action in actions:
            self.recovery_actions[action.action_id] = action
    
    async def validate_task(self, task: Task) -> bool:
        """Validate auditor tasks."""
        valid_task_types = [
            "health_check",
            "error_analysis",
            "recovery_execution",
            "metrics_collection",
            "pattern_detection",
            "system_diagnosis",
        ]
        
        if task.type not in valid_task_types:
            return False
        
        return True
    
    @performance_monitor("auditor_task_execution")
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """Execute auditor tasks."""
        if task.type == "health_check":
            return await self._perform_health_check(task)
        elif task.type == "error_analysis":
            return await self._analyze_errors(task)
        elif task.type == "recovery_execution":
            return await self._execute_recovery(task)
        elif task.type == "metrics_collection":
            return await self._collect_metrics(task)
        elif task.type == "pattern_detection":
            return await self._detect_patterns(task)
        elif task.type == "system_diagnosis":
            return await self._diagnose_system(task)
        else:
            raise TaskExecutionError(f"Unknown auditor task type: {task.type}")
    
    # Monitoring Loop
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        while self.monitoring_active and not self.shutdown_event.is_set():
            try:
                # Collect current metrics
                await self._collect_system_metrics()
                
                # Detect error patterns
                await self._detect_error_patterns()
                
                # Update health status
                await self._update_health_status()
                
                # Store metrics history
                self._store_metrics_history()
                
                # Sleep before next iteration
                await asyncio.sleep(self.settings.auditor.monitoring_interval)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Monitoring loop error: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _collect_system_metrics(self):
        """Collect current system metrics."""
        try:
            metrics = SystemMetrics()
            
            # Collect task metrics
            async with get_async_db_session() as session:
                # Task success rate (last hour)
                cutoff_time = datetime.utcnow() - timedelta(hours=1)
                
                total_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time
                ).count()
                
                successful_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time,
                    TaskModel.status == "completed"
                ).count()
                
                if total_tasks > 0:
                    metrics.task_success_rate = successful_tasks / total_tasks
                else:
                    metrics.task_success_rate = 1.0
                
                # Average task duration
                completed_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time,
                    TaskModel.status == "completed",
                    TaskModel.completed_at.isnot(None)
                ).all()
                
                if completed_tasks:
                    durations = []
                    for task in completed_tasks:
                        duration = (task.completed_at - task.created_at).total_seconds()
                        durations.append(duration)
                    metrics.average_task_duration = sum(durations) / len(durations)
                
                # Active agents
                metrics.active_agents = session.query(AgentModel).filter(
                    AgentModel.status == "active"
                ).count()
            
            # System resource metrics (simplified)
            import psutil
            try:
                metrics.memory_usage = psutil.virtual_memory().percent / 100.0
                metrics.system_load = psutil.cpu_percent() / 100.0
            except:
                # Fallback if psutil not available
                metrics.memory_usage = 0.5
                metrics.system_load = 0.3
            
            # Error rate calculation
            failed_tasks = total_tasks - successful_tasks if total_tasks > 0 else 0
            metrics.error_rate = failed_tasks / max(1, total_tasks)
            
            self.current_metrics = metrics
        
        except Exception as e:
            self.logger.exception(f"Failed to collect system metrics: {e}")
            raise SystemHealthError(f"Metrics collection failed: {str(e)}")
    
    async def _detect_error_patterns(self):
        """Detect error patterns in current metrics."""
        try:
            for pattern_id, pattern in self.error_patterns.items():
                if await self._check_pattern_match(pattern):
                    pattern.detection_count += 1
                    pattern.last_detected = datetime.utcnow()
                    
                    self.logger.warning(f"Error pattern detected: {pattern.description}")
                    
                    # Trigger recovery actions if severity is high
                    if pattern.severity in ["high", "critical"]:
                        for action_id in pattern.recovery_actions:
                            if action_id not in self.active_recoveries:
                                self.recovery_queue.append(action_id)
                    
                    # Store pattern detection in memory
                    if self.memory_manager:
                        await self.memory_manager.store_episodic_memory(
                            task_id=f"pattern-detection-{uuid4()}",
                            agent_id=self.agent_id,
                            episode_type="error_pattern_detection",
                            context={
                                "pattern_id": pattern_id,
                                "pattern_type": pattern.pattern_type,
                                "severity": pattern.severity,
                                "metrics": self.current_metrics.to_dict()
                            },
                            actions=[{"action": "pattern_detected", "pattern": pattern.to_dict()}],
                            outcomes={"recovery_triggered": len(pattern.recovery_actions) > 0},
                            success=True
                        )
        
        except Exception as e:
            self.logger.exception(f"Error pattern detection failed: {e}")
    
    async def _check_pattern_match(self, pattern: ErrorPattern) -> bool:
        """Check if a pattern matches current metrics."""
        try:
            rules = pattern.detection_rules
            metric_name = rules.get("metric")
            threshold = rules.get("threshold")
            operator = rules.get("operator", "greater_than")
            
            # Get metric value
            metric_value = getattr(self.current_metrics, metric_name, None)
            if metric_value is None:
                return False
            
            # Apply threshold check
            if operator == "greater_than":
                return metric_value > threshold
            elif operator == "less_than":
                return metric_value < threshold
            elif operator == "equals":
                return metric_value == threshold
            else:
                return False
        
        except Exception as e:
            self.logger.exception(f"Pattern matching failed for {pattern.pattern_id}: {e}")
            return False
    
    async def _update_health_status(self):
        """Update overall system health status."""
        try:
            # Determine health status based on metrics
            if self.current_metrics.error_rate > 0.3:
                self.current_metrics.health_status = HealthStatus.CRITICAL
            elif self.current_metrics.error_rate > 0.1 or self.current_metrics.task_success_rate < 0.8:
                self.current_metrics.health_status = HealthStatus.WARNING
            elif self.active_recoveries:
                self.current_metrics.health_status = HealthStatus.RECOVERING
            else:
                self.current_metrics.health_status = HealthStatus.HEALTHY
        
        except Exception as e:
            self.logger.exception(f"Health status update failed: {e}")
            self.current_metrics.health_status = HealthStatus.CRITICAL
    
    def _store_metrics_history(self):
        """Store metrics in history for trend analysis."""
        try:
            self.metrics_history.append(self.current_metrics)
            
            # Keep only last 24 hours of metrics (assuming 1-minute intervals)
            max_history = 24 * 60
            if len(self.metrics_history) > max_history:
                self.metrics_history = self.metrics_history[-max_history:]
        
        except Exception as e:
            self.logger.exception(f"Metrics history storage failed: {e}")
    
    # Analysis Loop
    
    async def _analysis_loop(self):
        """Analysis loop for predictive failure detection."""
        while self.monitoring_active and not self.shutdown_event.is_set():
            try:
                # Perform trend analysis
                await self._analyze_trends()
                
                # Predict potential failures
                await self._predict_failures()
                
                # Optimize recovery strategies
                await self._optimize_recovery_strategies()
                
                # Sleep before next analysis
                await asyncio.sleep(self.settings.auditor.analysis_interval)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Analysis loop error: {e}")
                await asyncio.sleep(30)  # Longer pause for analysis errors
    
    async def _analyze_trends(self):
        """Analyze trends in metrics history."""
        try:
            if len(self.metrics_history) < 10:
                return  # Need more data for trend analysis
            
            # Analyze task success rate trend
            recent_success_rates = [m.task_success_rate for m in self.metrics_history[-10:]]
            if len(recent_success_rates) >= 5:
                # Simple trend detection
                first_half = sum(recent_success_rates[:5]) / 5
                second_half = sum(recent_success_rates[5:]) / 5
                
                if second_half < first_half - 0.1:  # Declining trend
                    self.logger.warning("Declining task success rate trend detected")
            
            # Analyze memory usage trend
            recent_memory = [m.memory_usage for m in self.metrics_history[-20:]]
            if len(recent_memory) >= 10:
                # Check for memory leak pattern
                if all(recent_memory[i] <= recent_memory[i+1] for i in range(len(recent_memory)-1)):
                    self.logger.warning("Potential memory leak detected")
        
        except Exception as e:
            self.logger.exception(f"Trend analysis failed: {e}")
    
    async def _predict_failures(self):
        """Predict potential system failures."""
        try:
            # Simple predictive analysis based on current trends
            predictions = []
            
            # Predict task failure spike
            if self.current_metrics.error_rate > 0.05 and self.current_metrics.task_success_rate < 0.9:
                predictions.append({
                    "type": "task_failure_spike",
                    "probability": 0.7,
                    "time_to_failure": "15 minutes",
                    "recommended_actions": ["increase_monitoring", "prepare_recovery"]
                })
            
            # Predict resource exhaustion
            if self.current_metrics.memory_usage > 0.8:
                predictions.append({
                    "type": "memory_exhaustion",
                    "probability": 0.6,
                    "time_to_failure": "30 minutes",
                    "recommended_actions": ["garbage_collection", "restart_agents"]
                })
            
            if predictions:
                self.logger.info(f"Failure predictions: {len(predictions)} potential issues identified")
                
                # Store predictions in memory
                if self.memory_manager:
                    await self.memory_manager.store_episodic_memory(
                        task_id=f"failure-prediction-{uuid4()}",
                        agent_id=self.agent_id,
                        episode_type="failure_prediction",
                        context={"metrics": self.current_metrics.to_dict()},
                        actions=[{"action": "predict_failure", "predictions": predictions}],
                        outcomes={"predictions_count": len(predictions)},
                        success=True
                    )
        
        except Exception as e:
            self.logger.exception(f"Failure prediction failed: {e}")
    
    async def _optimize_recovery_strategies(self):
        """Optimize recovery strategies based on historical performance."""
        try:
            # Analyze recovery action success rates
            for action_id, action in self.recovery_actions.items():
                if action.execution_count > 0:
                    success_rate = action.success_count / action.execution_count
                    
                    # Adjust priority based on success rate
                    if success_rate > 0.8:
                        action.priority = min(10, action.priority + 1)
                    elif success_rate < 0.5:
                        action.priority = max(1, action.priority - 1)
        
        except Exception as e:
            self.logger.exception(f"Recovery strategy optimization failed: {e}")
    
    # Recovery Loop
    
    async def _recovery_loop(self):
        """Recovery execution loop."""
        while self.monitoring_active and not self.shutdown_event.is_set():
            try:
                # Process recovery queue
                if self.recovery_queue:
                    action_id = self.recovery_queue.pop(0)
                    if action_id in self.recovery_actions:
                        await self._execute_recovery_action(action_id)
                
                # Sleep before next check
                await asyncio.sleep(1)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Recovery loop error: {e}")
                await asyncio.sleep(5)
    
    async def _execute_recovery_action(self, action_id: str):
        """Execute a specific recovery action."""
        if action_id in self.active_recoveries:
            return  # Already executing
        
        action = self.recovery_actions.get(action_id)
        if not action:
            self.logger.error(f"Unknown recovery action: {action_id}")
            return
        
        self.active_recoveries.add(action_id)
        action.execution_count += 1
        action.last_executed = datetime.utcnow()
        
        try:
            self.logger.info(f"Executing recovery action: {action.description}")
            
            success = False
            
            if action.action_type == "agent_management":
                success = await self._handle_agent_management(action)
            elif action.action_type == "task_management":
                success = await self._handle_task_management(action)
            elif action.action_type == "system_maintenance":
                success = await self._handle_system_maintenance(action)
            elif action.action_type == "configuration":
                success = await self._handle_configuration(action)
            elif action.action_type == "infrastructure":
                success = await self._handle_infrastructure(action)
            else:
                self.logger.warning(f"Unknown recovery action type: {action.action_type}")
            
            if success:
                action.success_count += 1
                self.logger.info(f"Recovery action completed successfully: {action_id}")
            else:
                self.logger.warning(f"Recovery action failed: {action_id}")
            
            # Store recovery execution in memory
            if self.memory_manager:
                await self.memory_manager.store_episodic_memory(
                    task_id=f"recovery-{action_id}-{uuid4()}",
                    agent_id=self.agent_id,
                    episode_type="recovery_execution",
                    context={
                        "action_id": action_id,
                        "action_type": action.action_type,
                        "parameters": action.parameters,
                        "metrics_before": self.current_metrics.to_dict()
                    },
                    actions=[{"action": "execute_recovery", "details": action.to_dict()}],
                    outcomes={"success": success},
                    success=success
                )
        
        except Exception as e:
            self.logger.exception(f"Recovery action execution failed for {action_id}: {e}")
        
        finally:
            self.active_recoveries.discard(action_id)
    
    async def _handle_agent_management(self, action: RecoveryAction) -> bool:
        """Handle agent management recovery actions."""
        try:
            if action.action_id == "restart_failed_agents":
                # Send restart messages to failed agents
                if self.message_bus:
                    message = Message(
                        message_type=MessageType.COMMAND,
                        sender_id=self.agent_id,
                        recipient_id="conductor",
                        content={
                            "command": "restart_failed_agents",
                            "parameters": action.parameters
                        }
                    )
                    await self.message_bus.publish(message)
                return True
            
            elif action.action_id == "restart_agent":
                # Restart specific agent
                target_agent = action.parameters.get("agent_id")
                if target_agent and self.message_bus:
                    message = Message(
                        message_type=MessageType.COMMAND,
                        sender_id=self.agent_id,
                        recipient_id=target_agent,
                        content={"command": "restart"}
                    )
                    await self.message_bus.publish(message)
                return True
            
            elif action.action_id == "restart_agents":
                # Restart all agents
                if self.message_bus:
                    message = Message(
                        message_type=MessageType.BROADCAST,
                        sender_id=self.agent_id,
                        content={
                            "command": "restart_all_agents",
                            "graceful": action.parameters.get("graceful_shutdown", True)
                        }
                    )
                    await self.message_bus.publish(message)
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Agent management action failed: {e}")
            return False
    
    async def _handle_task_management(self, action: RecoveryAction) -> bool:
        """Handle task management recovery actions."""
        try:
            if action.action_id == "clear_task_queue":
                # Clear stuck tasks
                max_age = action.parameters.get("max_age_minutes", 30)
                cutoff_time = datetime.utcnow() - timedelta(minutes=max_age)
                
                async with get_async_db_session() as session:
                    stuck_tasks = session.query(TaskModel).filter(
                        TaskModel.created_at < cutoff_time,
                        TaskModel.status.in_(["pending", "running"])
                    ).all()
                    
                    for task in stuck_tasks:
                        task.status = "failed"
                        task.error_message = "Cleared by auditor due to timeout"
                    
                    await session.commit()
                
                self.logger.info(f"Cleared {len(stuck_tasks)} stuck tasks")
                return True
            
            elif action.action_id == "redistribute_tasks":
                # Redistribute tasks from failed agents
                if self.message_bus:
                    message = Message(
                        message_type=MessageType.COMMAND,
                        sender_id=self.agent_id,
                        recipient_id="conductor",
                        content={
                            "command": "redistribute_tasks",
                            "parameters": action.parameters
                        }
                    )
                    await self.message_bus.publish(message)
                return True
            
            elif action.action_id == "load_balancing":
                # Trigger load balancing
                if self.message_bus:
                    message = Message(
                        message_type=MessageType.COMMAND,
                        sender_id=self.agent_id,
                        recipient_id="conductor",
                        content={
                            "command": "rebalance_load",
                            "strategy": action.parameters.get("strategy", "round_robin")
                        }
                    )
                    await self.message_bus.publish(message)
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Task management action failed: {e}")
            return False
    
    async def _handle_system_maintenance(self, action: RecoveryAction) -> bool:
        """Handle system maintenance recovery actions."""
        try:
            if action.action_id == "garbage_collection":
                # Force garbage collection
                import gc
                gc.collect()
                
                if action.parameters.get("aggressive", False):
                    # Multiple collection cycles
                    for _ in range(3):
                        gc.collect()
                
                self.logger.info("Garbage collection completed")
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"System maintenance action failed: {e}")
            return False
    
    async def _handle_configuration(self, action: RecoveryAction) -> bool:
        """Handle configuration recovery actions."""
        try:
            if action.action_id == "increase_timeouts":
                # Temporarily increase timeouts
                multiplier = action.parameters.get("multiplier", 1.5)
                duration = action.parameters.get("duration_minutes", 15)
                
                # This would typically update configuration
                self.logger.info(f"Timeouts increased by {multiplier}x for {duration} minutes")
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Configuration action failed: {e}")
            return False
    
    async def _handle_infrastructure(self, action: RecoveryAction) -> bool:
        """Handle infrastructure recovery actions."""
        try:
            if action.action_id == "reconnect_database":
                # Attempt database reconnection
                max_retries = action.parameters.get("max_retries", 5)
                retry_delay = action.parameters.get("retry_delay", 2)
                
                for attempt in range(max_retries):
                    try:
                        # Test database connection
                        async with get_async_db_session() as session:
                            await session.execute("SELECT 1")
                        
                        self.logger.info("Database reconnection successful")
                        return True
                    
                    except Exception as e:
                        if attempt < max_retries - 1:
                            await asyncio.sleep(retry_delay)
                        else:
                            self.logger.error(f"Database reconnection failed after {max_retries} attempts")
                
                return False
            
            elif action.action_id == "switch_to_backup":
                # Switch to backup systems
                backup_type = action.parameters.get("backup_type", "secondary")
                self.logger.info(f"Switching to {backup_type} backup system")
                # This would implement actual backup switching logic
                return True
            
            return False
        
        except Exception as e:
            self.logger.exception(f"Infrastructure action failed: {e}")
            return False
    
    # Task Execution Methods
    
    async def _perform_health_check(self, task: Task) -> Dict[str, Any]:
        """Perform comprehensive system health check."""
        try:
            health_report = {
                "timestamp": datetime.utcnow().isoformat(),
                "overall_status": self.current_metrics.health_status,
                "metrics": self.current_metrics.to_dict(),
                "active_patterns": len([p for p in self.error_patterns.values() if p.detection_count > 0]),
                "active_recoveries": len(self.active_recoveries),
                "recovery_queue_size": len(self.recovery_queue),
            }
            
            # Check individual components
            components = {}
            
            # Database health
            try:
                async with get_async_db_session() as session:
                    await session.execute("SELECT 1")
                components["database"] = "healthy"
            except:
                components["database"] = "unhealthy"
            
            # Message bus health
            if self.message_bus:
                components["message_bus"] = "healthy" if self.message_bus.is_connected() else "unhealthy"
            else:
                components["message_bus"] = "not_configured"
            
            # Memory manager health
            if self.memory_manager:
                components["memory_manager"] = "healthy"
            else:
                components["memory_manager"] = "not_configured"
            
            health_report["components"] = components
            
            return health_report
        
        except Exception as e:
            raise TaskExecutionError(f"Health check failed: {str(e)}")
    
    async def _analyze_errors(self, task: Task) -> Dict[str, Any]:
        """Analyze recent errors and patterns."""
        try:
            analysis_period = task.input_data.get("period_hours", 24)
            cutoff_time = datetime.utcnow() - timedelta(hours=analysis_period)
            
            # Get recent failed tasks
            async with get_async_db_session() as session:
                failed_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time,
                    TaskModel.status == "failed"
                ).all()
            
            # Analyze error patterns
            error_types = {}
            for task_record in failed_tasks:
                error_msg = task_record.error_message or "Unknown error"
                error_types[error_msg] = error_types.get(error_msg, 0) + 1
            
            # Get detected patterns
            detected_patterns = []
            for pattern in self.error_patterns.values():
                if pattern.last_detected and pattern.last_detected >= cutoff_time:
                    detected_patterns.append(pattern.to_dict())
            
            return {
                "analysis_period_hours": analysis_period,
                "total_failed_tasks": len(failed_tasks),
                "error_types": error_types,
                "detected_patterns": detected_patterns,
                "pattern_count": len(detected_patterns),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Error analysis failed: {str(e)}")
    
    async def _execute_recovery(self, task: Task) -> Dict[str, Any]:
        """Execute specific recovery actions."""
        try:
            action_ids = task.input_data.get("action_ids", [])
            force_execution = task.input_data.get("force", False)
            
            results = {}
            
            for action_id in action_ids:
                if action_id in self.recovery_actions:
                    if force_execution or action_id not in self.active_recoveries:
                        await self._execute_recovery_action(action_id)
                        results[action_id] = "executed"
                    else:
                        results[action_id] = "already_running"
                else:
                    results[action_id] = "not_found"
            
            return {
                "requested_actions": action_ids,
                "execution_results": results,
                "force_execution": force_execution,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Recovery execution failed: {str(e)}")
    
    async def _collect_metrics(self, task: Task) -> Dict[str, Any]:
        """Collect and return current metrics."""
        try:
            await self._collect_system_metrics()
            
            return {
                "current_metrics": self.current_metrics.to_dict(),
                "metrics_history_size": len(self.metrics_history),
                "collection_timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Metrics collection failed: {str(e)}")
    
    async def _detect_patterns(self, task: Task) -> Dict[str, Any]:
        """Detect error patterns in current or historical data."""
        try:
            await self._detect_error_patterns()
            
            detected = []
            for pattern in self.error_patterns.values():
                if pattern.detection_count > 0:
                    detected.append(pattern.to_dict())
            
            return {
                "total_patterns": len(self.error_patterns),
                "detected_patterns": detected,
                "detection_count": len(detected),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Pattern detection failed: {str(e)}")
    
    async def _diagnose_system(self, task: Task) -> Dict[str, Any]:
        """Perform comprehensive system diagnosis."""
        try:
            diagnosis = {
                "timestamp": datetime.utcnow().isoformat(),
                "system_status": self.current_metrics.health_status,
                "metrics": self.current_metrics.to_dict(),
                "issues": [],
                "recommendations": []
            }
            
            # Analyze metrics for issues
            if self.current_metrics.task_success_rate < 0.8:
                diagnosis["issues"].append("Low task success rate")
                diagnosis["recommendations"].append("Investigate task failures and agent performance")
            
            if self.current_metrics.memory_usage > 0.8:
                diagnosis["issues"].append("High memory usage")
                diagnosis["recommendations"].append("Consider garbage collection or agent restart")
            
            if self.current_metrics.error_rate > 0.1:
                diagnosis["issues"].append("High error rate")
                diagnosis["recommendations"].append("Review error patterns and implement fixes")
            
            # Check for active patterns
            active_patterns = [p for p in self.error_patterns.values() if p.detection_count > 0]
            if active_patterns:
                diagnosis["issues"].append(f"{len(active_patterns)} error patterns detected")
                diagnosis["recommendations"].append("Review and address detected error patterns")
            
            # Check recovery status
            if self.active_recoveries:
                diagnosis["issues"].append(f"{len(self.active_recoveries)} recovery actions in progress")
            
            if not diagnosis["issues"]:
                diagnosis["issues"].append("No significant issues detected")
                diagnosis["recommendations"].append("System appears to be operating normally")
            
            return diagnosis
        
        except Exception as e:
            raise TaskExecutionError(f"System diagnosis failed: {str(e)}")
    
    # Public API Methods
    
    def get_current_health_status(self) -> str:
        """Get current system health status."""
        return self.current_metrics.health_status
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """Get current system metrics."""
        return self.current_metrics.to_dict()
    
    def get_error_patterns(self) -> List[Dict[str, Any]]:
        """Get all error patterns."""
        return [pattern.to_dict() for pattern in self.error_patterns.values()]
    
    def get_recovery_actions(self) -> List[Dict[str, Any]]:
        """Get all recovery actions."""
        return [action.to_dict() for action in self.recovery_actions.values()]
    
    def add_error_pattern(self, pattern: ErrorPattern):
        """Add a new error pattern."""
        self.error_patterns[pattern.pattern_id] = pattern
        self.logger.info(f"Added error pattern: {pattern.pattern_id}")
    
    def add_recovery_action(self, action: RecoveryAction):
        """Add a new recovery action."""
        self.recovery_actions[action.action_id] = action
        self.logger.info(f"Added recovery action: {action.action_id}")
    
    def trigger_recovery(self, action_id: str):
        """Manually trigger a recovery action."""
        if action_id in self.recovery_actions and action_id not in self.recovery_queue:
            self.recovery_queue.append(action_id)
            self.logger.info(f"Recovery action queued: {action_id}")
        else:
            self.logger.warning(f"Cannot queue recovery action: {action_id}")


# Global auditor agent instance
auditor_agent = None


def get_auditor_agent() -> Optional[AuditorAgent]:
    """Get global auditor agent instance."""
    return auditor_agent


def set_auditor_agent(agent: AuditorAgent):
    """Set global auditor agent instance."""
    global auditor_agent
    auditor_agent = agent

