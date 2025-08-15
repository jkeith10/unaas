"""
Base agent class for UNAAS.

This module provides the foundational BaseAgent class that all specialized agents
inherit from, implementing core functionality for communication, task execution,
error handling, and memory integration.
"""

import asyncio
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Type, Union
from uuid import uuid4

from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.exceptions import (
    AgentError,
    AgentBusyError,
    AgentTimeoutError,
    TaskExecutionError,
    TaskValidationError,
)
from ..core.logging import get_logger, performance_monitor
from ..communication.message_bus import MessageBus, Message
from ..memory.manager import MemoryManager


class AgentStatus(Enum):
    """Agent status enumeration."""
    INACTIVE = "inactive"
    ACTIVE = "active"
    BUSY = "busy"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class TaskStatus(Enum):
    """Task status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class TaskPriority(Enum):
    """Task priority enumeration."""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class Task(BaseModel):
    """Task model for agent execution."""
    
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: str
    priority: TaskPriority = TaskPriority.NORMAL
    input_data: Dict[str, Any] = Field(default_factory=dict)
    output_data: Dict[str, Any] = Field(default_factory=dict)
    error_data: Dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    timeout_seconds: int = 300
    max_retries: int = 3
    retry_count: int = 0
    parent_task_id: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    def is_expired(self) -> bool:
        """Check if task has expired."""
        if self.started_at:
            return datetime.utcnow() > self.started_at + timedelta(seconds=self.timeout_seconds)
        return datetime.utcnow() > self.created_at + timedelta(seconds=self.timeout_seconds * 2)
    
    def can_retry(self) -> bool:
        """Check if task can be retried."""
        return self.retry_count < self.max_retries
    
    def duration(self) -> Optional[float]:
        """Get task execution duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


class AgentCapability(BaseModel):
    """Agent capability model."""
    
    name: str
    description: str
    version: str = "1.0.0"
    parameters: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class AgentConfiguration(BaseModel):
    """Agent configuration model."""
    
    max_concurrent_tasks: int = 1
    heartbeat_interval: int = 30
    task_timeout: int = 300
    max_retries: int = 3
    memory_enabled: bool = True
    logging_level: str = "INFO"
    custom_settings: Dict[str, Any] = Field(default_factory=dict)


class BaseAgent(ABC):
    """
    Base agent class providing core functionality for all UNAAS agents.
    
    This class implements the fundamental agent behavior including:
    - Task execution and management
    - Inter-agent communication
    - Memory integration
    - Error handling and recovery
    - Performance monitoring
    - Health checking
    """
    
    def __init__(
        self,
        agent_id: str,
        name: str,
        agent_type: str,
        capabilities: List[AgentCapability],
        configuration: Optional[AgentConfiguration] = None,
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
    ):
        self.agent_id = agent_id
        self.name = name
        self.agent_type = agent_type
        self.capabilities = {cap.name: cap for cap in capabilities}
        self.configuration = configuration or AgentConfiguration()
        
        # Core components
        self.settings = get_settings()
        self.logger = get_logger(f"unaas.agents.{self.agent_type}.{self.name}")
        self.message_bus = message_bus
        self.memory_manager = memory_manager
        
        # State management
        self.status = AgentStatus.INACTIVE
        self.current_tasks: Dict[str, Task] = {}
        self.task_queue: List[Task] = []
        self.last_heartbeat = datetime.utcnow()
        self.error_count = 0
        self.total_tasks_completed = 0
        self.total_tasks_failed = 0
        
        # Synchronization
        self._task_lock = asyncio.Lock()
        self._status_lock = asyncio.Lock()
        self._shutdown_event = asyncio.Event()
        
        # Background tasks
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._task_processor_task: Optional[asyncio.Task] = None
        
        self.logger.info(
            "Agent initialized",
            agent_id=self.agent_id,
            agent_type=self.agent_type,
            capabilities=list(self.capabilities.keys())
        )
    
    async def start(self):
        """Start the agent and its background tasks."""
        async with self._status_lock:
            if self.status != AgentStatus.INACTIVE:
                raise AgentError(f"Agent {self.agent_id} is already started")
            
            self.status = AgentStatus.ACTIVE
            self.last_heartbeat = datetime.utcnow()
        
        # Start background tasks
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        self._task_processor_task = asyncio.create_task(self._task_processor_loop())
        
        # Register with message bus if available
        if self.message_bus:
            await self.message_bus.register_agent(self)
        
        self.logger.info("Agent started", agent_id=self.agent_id)
    
    async def stop(self):
        """Stop the agent and cleanup resources."""
        async with self._status_lock:
            if self.status == AgentStatus.INACTIVE:
                return
            
            self.status = AgentStatus.INACTIVE
        
        # Signal shutdown
        self._shutdown_event.set()
        
        # Cancel background tasks
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
        if self._task_processor_task:
            self._task_processor_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self._heartbeat_task,
            self._task_processor_task,
            return_exceptions=True
        )
        
        # Unregister from message bus
        if self.message_bus:
            await self.message_bus.unregister_agent(self.agent_id)
        
        self.logger.info("Agent stopped", agent_id=self.agent_id)
    
    async def submit_task(self, task: Task) -> str:
        """Submit a task for execution."""
        if self.status not in [AgentStatus.ACTIVE, AgentStatus.BUSY]:
            raise AgentError(f"Agent {self.agent_id} is not available for tasks")
        
        # Validate task
        await self._validate_task(task)
        
        # Set agent ID
        task.agent_id = self.agent_id
        
        async with self._task_lock:
            # Check if we can accept more tasks
            if len(self.current_tasks) >= self.configuration.max_concurrent_tasks:
                if task.priority == TaskPriority.CRITICAL:
                    # For critical tasks, queue them
                    self.task_queue.append(task)
                    self.task_queue.sort(key=lambda t: t.priority.value, reverse=True)
                else:
                    raise AgentBusyError(f"Agent {self.agent_id} is at maximum capacity")
            else:
                # Add to current tasks
                self.current_tasks[task.id] = task
        
        self.logger.info(
            "Task submitted",
            task_id=task.id,
            task_type=task.type,
            priority=task.priority.value
        )
        
        return task.id
    
    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get the status of a specific task."""
        async with self._task_lock:
            if task_id in self.current_tasks:
                return self.current_tasks[task_id].status
            
            # Check if task is in queue
            for task in self.task_queue:
                if task.id == task_id:
                    return task.status
        
        return None
    
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a specific task."""
        async with self._task_lock:
            # Check current tasks
            if task_id in self.current_tasks:
                task = self.current_tasks[task_id]
                if task.status == TaskStatus.RUNNING:
                    # Task is running, mark for cancellation
                    task.status = TaskStatus.CANCELLED
                    task.completed_at = datetime.utcnow()
                    return True
                elif task.status == TaskStatus.PENDING:
                    # Task is pending, remove it
                    del self.current_tasks[task_id]
                    return True
            
            # Check task queue
            for i, task in enumerate(self.task_queue):
                if task.id == task_id:
                    task.status = TaskStatus.CANCELLED
                    task.completed_at = datetime.utcnow()
                    del self.task_queue[i]
                    return True
        
        return False
    
    async def get_status(self) -> Dict[str, Any]:
        """Get comprehensive agent status."""
        async with self._task_lock:
            current_task_count = len(self.current_tasks)
            queued_task_count = len(self.task_queue)
        
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "type": self.agent_type,
            "status": self.status.value,
            "capabilities": list(self.capabilities.keys()),
            "current_tasks": current_task_count,
            "queued_tasks": queued_task_count,
            "max_concurrent_tasks": self.configuration.max_concurrent_tasks,
            "last_heartbeat": self.last_heartbeat.isoformat(),
            "total_completed": self.total_tasks_completed,
            "total_failed": self.total_tasks_failed,
            "error_count": self.error_count,
            "uptime": (datetime.utcnow() - self.last_heartbeat).total_seconds(),
        }
    
    async def handle_message(self, message: Message):
        """Handle incoming messages from other agents."""
        self.logger.debug(
            "Message received",
            sender_id=message.sender_id,
            message_type=message.message_type
        )
        
        try:
            if message.message_type == "task_request":
                await self._handle_task_request_message(message)
            elif message.message_type == "task_status":
                await self._handle_task_status_message(message)
            elif message.message_type == "health_check":
                await self._handle_health_check_message(message)
            else:
                await self._handle_custom_message(message)
        except Exception as e:
            self.logger.exception(
                "Error handling message",
                message_id=message.id,
                error=str(e)
            )
    
    @abstractmethod
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """
        Execute a specific task.
        
        This method must be implemented by subclasses to provide
        domain-specific task execution logic.
        
        Args:
            task: The task to execute
            
        Returns:
            Dict containing the task results
            
        Raises:
            TaskExecutionError: If task execution fails
        """
        pass
    
    @abstractmethod
    async def validate_task(self, task: Task) -> bool:
        """
        Validate a task before execution.
        
        This method must be implemented by subclasses to provide
        domain-specific task validation logic.
        
        Args:
            task: The task to validate
            
        Returns:
            True if task is valid
            
        Raises:
            TaskValidationError: If task validation fails
        """
        pass
    
    async def _validate_task(self, task: Task):
        """Internal task validation."""
        # Basic validation
        if not task.type:
            raise TaskValidationError("Task type is required")
        
        if task.timeout_seconds <= 0:
            raise TaskValidationError("Task timeout must be positive")
        
        if task.max_retries < 0:
            raise TaskValidationError("Max retries cannot be negative")
        
        # Check if agent has required capability
        if not await self._has_capability_for_task(task):
            raise TaskValidationError(
                f"Agent {self.agent_id} does not have capability for task type {task.type}"
            )
        
        # Delegate to subclass validation
        await self.validate_task(task)
    
    async def _has_capability_for_task(self, task: Task) -> bool:
        """Check if agent has capability to execute task."""
        # Default implementation checks if task type matches any capability
        return task.type in self.capabilities
    
    async def _heartbeat_loop(self):
        """Background heartbeat loop."""
        while not self._shutdown_event.is_set():
            try:
                await self._send_heartbeat()
                await asyncio.sleep(self.configuration.heartbeat_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception("Heartbeat error", error=str(e))
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _send_heartbeat(self):
        """Send heartbeat signal."""
        self.last_heartbeat = datetime.utcnow()
        
        if self.message_bus:
            heartbeat_message = Message(
                sender_id=self.agent_id,
                receiver_id="system",
                message_type="heartbeat",
                content={
                    "timestamp": self.last_heartbeat.isoformat(),
                    "status": self.status.value,
                    "task_count": len(self.current_tasks),
                }
            )
            await self.message_bus.send_message(heartbeat_message)
    
    async def _task_processor_loop(self):
        """Background task processing loop."""
        while not self._shutdown_event.is_set():
            try:
                await self._process_tasks()
                await asyncio.sleep(1)  # Brief pause between processing cycles
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception("Task processor error", error=str(e))
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _process_tasks(self):
        """Process pending and running tasks."""
        async with self._task_lock:
            # Move tasks from queue to current tasks if capacity allows
            while (
                self.task_queue and 
                len(self.current_tasks) < self.configuration.max_concurrent_tasks
            ):
                task = self.task_queue.pop(0)
                self.current_tasks[task.id] = task
            
            # Process current tasks
            tasks_to_remove = []
            for task_id, task in self.current_tasks.items():
                if task.status == TaskStatus.PENDING:
                    # Start pending task
                    asyncio.create_task(self._execute_task_wrapper(task))
                elif task.status in [
                    TaskStatus.COMPLETED,
                    TaskStatus.FAILED,
                    TaskStatus.CANCELLED,
                    TaskStatus.TIMEOUT
                ]:
                    # Remove completed tasks
                    tasks_to_remove.append(task_id)
            
            # Remove completed tasks
            for task_id in tasks_to_remove:
                del self.current_tasks[task_id]
            
            # Update agent status
            if self.current_tasks:
                if self.status == AgentStatus.ACTIVE:
                    self.status = AgentStatus.BUSY
            else:
                if self.status == AgentStatus.BUSY:
                    self.status = AgentStatus.ACTIVE
    
    @performance_monitor("task_execution")
    async def _execute_task_wrapper(self, task: Task):
        """Wrapper for task execution with error handling and monitoring."""
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.utcnow()
        
        self.logger.info(
            "Task execution started",
            task_id=task.id,
            task_type=task.type
        )
        
        try:
            # Check for timeout
            if task.is_expired():
                raise AgentTimeoutError(f"Task {task.id} expired before execution")
            
            # Execute task with timeout
            result = await asyncio.wait_for(
                self.execute_task(task),
                timeout=task.timeout_seconds
            )
            
            # Task completed successfully
            task.output_data = result
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            self.total_tasks_completed += 1
            
            self.logger.info(
                "Task execution completed",
                task_id=task.id,
                duration=task.duration()
            )
            
            # Store in memory if enabled
            if self.configuration.memory_enabled and self.memory_manager:
                await self._store_task_memory(task, success=True)
        
        except asyncio.TimeoutError:
            task.status = TaskStatus.TIMEOUT
            task.completed_at = datetime.utcnow()
            task.error_data = {"error": "Task execution timeout"}
            
            self.total_tasks_failed += 1
            self.error_count += 1
            
            self.logger.error(
                "Task execution timeout",
                task_id=task.id,
                timeout=task.timeout_seconds
            )
        
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.completed_at = datetime.utcnow()
            task.error_data = {
                "error": str(e),
                "error_type": type(e).__name__,
                "retry_count": task.retry_count
            }
            
            self.total_tasks_failed += 1
            self.error_count += 1
            
            self.logger.exception(
                "Task execution failed",
                task_id=task.id,
                error=str(e)
            )
            
            # Check if task can be retried
            if task.can_retry():
                task.retry_count += 1
                task.status = TaskStatus.PENDING
                task.started_at = None
                
                self.logger.info(
                    "Task queued for retry",
                    task_id=task.id,
                    retry_count=task.retry_count
                )
            
            # Store in memory if enabled
            if self.configuration.memory_enabled and self.memory_manager:
                await self._store_task_memory(task, success=False)
    
    async def _store_task_memory(self, task: Task, success: bool):
        """Store task execution in memory."""
        try:
            episode_data = {
                "task_id": task.id,
                "agent_id": self.agent_id,
                "task_type": task.type,
                "input_data": task.input_data,
                "output_data": task.output_data,
                "error_data": task.error_data,
                "success": success,
                "duration": task.duration(),
                "retry_count": task.retry_count,
                "metadata": task.metadata
            }
            
            await self.memory_manager.store_episodic_memory(
                episode_type="task_execution",
                context=episode_data,
                actions=[],
                outcomes=task.output_data if success else task.error_data,
                success=success
            )
        except Exception as e:
            self.logger.exception("Failed to store task memory", error=str(e))
    
    async def _handle_task_request_message(self, message: Message):
        """Handle task request message."""
        try:
            task_data = message.content.get("task", {})
            task = Task(**task_data)
            task_id = await self.submit_task(task)
            
            # Send response
            response = Message(
                sender_id=self.agent_id,
                receiver_id=message.sender_id,
                message_type="task_response",
                content={"task_id": task_id, "status": "accepted"}
            )
            
            if self.message_bus:
                await self.message_bus.send_message(response)
        
        except Exception as e:
            # Send error response
            response = Message(
                sender_id=self.agent_id,
                receiver_id=message.sender_id,
                message_type="task_response",
                content={"status": "rejected", "error": str(e)}
            )
            
            if self.message_bus:
                await self.message_bus.send_message(response)
    
    async def _handle_task_status_message(self, message: Message):
        """Handle task status request message."""
        task_id = message.content.get("task_id")
        if task_id:
            status = await self.get_task_status(task_id)
            
            response = Message(
                sender_id=self.agent_id,
                receiver_id=message.sender_id,
                message_type="task_status_response",
                content={"task_id": task_id, "status": status.value if status else None}
            )
            
            if self.message_bus:
                await self.message_bus.send_message(response)
    
    async def _handle_health_check_message(self, message: Message):
        """Handle health check message."""
        status = await self.get_status()
        
        response = Message(
            sender_id=self.agent_id,
            receiver_id=message.sender_id,
            message_type="health_check_response",
            content=status
        )
        
        if self.message_bus:
            await self.message_bus.send_message(response)
    
    async def _handle_custom_message(self, message: Message):
        """Handle custom message types. Override in subclasses."""
        self.logger.warning(
            "Unhandled message type",
            message_type=message.message_type,
            sender_id=message.sender_id
        )
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(id={self.agent_id}, type={self.agent_type}, status={self.status.value})>"

