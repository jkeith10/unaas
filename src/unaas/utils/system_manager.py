"""
System Manager for UNAAS.

This module provides the main system orchestration and management
functionality, bringing together all components of the UNAAS system.
"""

import asyncio
import signal
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from ..agents.conductor import ConductorAgent
from ..agents.auditor import AuditorAgent, set_auditor_agent
from ..agents.worker_agents import (
    WebInteractionAgent,
    CodeExecutionAgent,
    DataProcessingAgent,
    GeneralWorkerAgent,
)
from ..communication.message_bus import MessageBus, get_message_bus, set_message_bus
from ..core.config import get_settings
from ..core.database import init_database, close_database
from ..core.logging import get_logger, setup_logging
from ..memory.manager import MemoryManager, get_memory_manager
from ..monitoring.error_handler import SelfCorrectionEngine, set_error_handler
from ..monitoring.health_monitor import HealthMonitor, set_health_monitor


class SystemState:
    """System state constants."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


class SystemManager:
    """
    Main system manager for UNAAS.
    
    Orchestrates the startup, operation, and shutdown of all system components
    including agents, message bus, memory manager, and monitoring systems.
    """
    
    def __init__(self):
        self.logger = get_logger(__name__)
        self.settings = get_settings()
        
        # System state
        self.state = SystemState.STOPPED
        self.start_time = None
        self.shutdown_event = asyncio.Event()
        
        # Core components
        self.message_bus: Optional[MessageBus] = None
        self.memory_manager: Optional[MemoryManager] = None
        self.error_handler: Optional[SelfCorrectionEngine] = None
        self.health_monitor: Optional[HealthMonitor] = None
        
        # Agents
        self.conductor_agent: Optional[ConductorAgent] = None
        self.auditor_agent: Optional[AuditorAgent] = None
        self.worker_agents: List[Any] = []
        
        # Background tasks
        self.system_tasks: List[asyncio.Task] = []
        
        # Signal handlers
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        if sys.platform != "win32":
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown")
        asyncio.create_task(self.stop())
    
    async def start(self) -> bool:
        """Start the UNAAS system."""
        try:
            self.logger.info("Starting UNAAS system...")
            self.state = SystemState.STARTING
            self.start_time = datetime.utcnow()
            
            # Initialize database
            await self._initialize_database()
            
            # Initialize core components
            await self._initialize_core_components()
            
            # Initialize agents
            await self._initialize_agents()
            
            # Start all components
            await self._start_components()
            
            # Start background tasks
            await self._start_background_tasks()
            
            self.state = SystemState.RUNNING
            self.logger.info("UNAAS system started successfully")
            
            return True
        
        except Exception as e:
            self.logger.exception(f"Failed to start UNAAS system: {e}")
            self.state = SystemState.ERROR
            await self.stop()
            return False
    
    async def stop(self) -> bool:
        """Stop the UNAAS system."""
        try:
            self.logger.info("Stopping UNAAS system...")
            self.state = SystemState.STOPPING
            self.shutdown_event.set()
            
            # Stop background tasks
            await self._stop_background_tasks()
            
            # Stop agents
            await self._stop_agents()
            
            # Stop core components
            await self._stop_core_components()
            
            # Close database
            await self._close_database()
            
            self.state = SystemState.STOPPED
            self.logger.info("UNAAS system stopped successfully")
            
            return True
        
        except Exception as e:
            self.logger.exception(f"Error during system shutdown: {e}")
            self.state = SystemState.ERROR
            return False
    
    async def restart(self) -> bool:
        """Restart the UNAAS system."""
        self.logger.info("Restarting UNAAS system...")
        
        # Stop the system
        stop_success = await self.stop()
        if not stop_success:
            self.logger.error("Failed to stop system during restart")
            return False
        
        # Wait a moment
        await asyncio.sleep(2)
        
        # Start the system
        start_success = await self.start()
        if not start_success:
            self.logger.error("Failed to start system during restart")
            return False
        
        self.logger.info("UNAAS system restarted successfully")
        return True
    
    async def _initialize_database(self):
        """Initialize the database."""
        self.logger.info("Initializing database...")
        await init_database()
        self.logger.info("Database initialized")
    
    async def _initialize_core_components(self):
        """Initialize core system components."""
        self.logger.info("Initializing core components...")
        
        # Initialize message bus
        self.message_bus = MessageBus()
        set_message_bus(self.message_bus)
        
        # Initialize memory manager
        self.memory_manager = MemoryManager()
        
        # Initialize error handler
        self.error_handler = SelfCorrectionEngine(self.memory_manager)
        set_error_handler(self.error_handler)
        
        # Initialize health monitor
        self.health_monitor = HealthMonitor(self.memory_manager)
        set_health_monitor(self.health_monitor)
        
        self.logger.info("Core components initialized")
    
    async def _initialize_agents(self):
        """Initialize all agents."""
        self.logger.info("Initializing agents...")
        
        # Initialize conductor agent
        self.conductor_agent = ConductorAgent(
            message_bus=self.message_bus,
            memory_manager=self.memory_manager,
        )
        
        # Initialize auditor agent
        self.auditor_agent = AuditorAgent(
            message_bus=self.message_bus,
            memory_manager=self.memory_manager,
        )
        set_auditor_agent(self.auditor_agent)
        
        # Initialize worker agents
        worker_agent_classes = [
            WebInteractionAgent,
            CodeExecutionAgent,
            DataProcessingAgent,
            GeneralWorkerAgent,
        ]
        
        for agent_class in worker_agent_classes:
            # Create multiple instances of each worker type for load balancing
            for i in range(self.settings.agents.workers_per_type):
                agent = agent_class(
                    agent_id=f"{agent_class.__name__.lower()}-{i+1}",
                    message_bus=self.message_bus,
                    memory_manager=self.memory_manager,
                )
                self.worker_agents.append(agent)
        
        self.logger.info(f"Initialized {len(self.worker_agents)} worker agents")
    
    async def _start_components(self):
        """Start all system components."""
        self.logger.info("Starting system components...")
        
        # Start message bus
        await self.message_bus.start()
        
        # Start memory manager
        await self.memory_manager.start()
        
        # Start health monitor
        await self.health_monitor.start()
        
        # Start agents
        await self.conductor_agent.start()
        await self.auditor_agent.start()
        
        for agent in self.worker_agents:
            await agent.start()
        
        self.logger.info("All components started")
    
    async def _start_background_tasks(self):
        """Start background system tasks."""
        self.logger.info("Starting background tasks...")
        
        # System monitoring task
        self.system_tasks.append(
            asyncio.create_task(self._system_monitoring_loop())
        )
        
        # Error learning task
        self.system_tasks.append(
            asyncio.create_task(self._error_learning_loop())
        )
        
        # Health reporting task
        self.system_tasks.append(
            asyncio.create_task(self._health_reporting_loop())
        )
        
        self.logger.info(f"Started {len(self.system_tasks)} background tasks")
    
    async def _stop_background_tasks(self):
        """Stop background system tasks."""
        self.logger.info("Stopping background tasks...")
        
        # Cancel all tasks
        for task in self.system_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self.system_tasks:
            await asyncio.gather(*self.system_tasks, return_exceptions=True)
        
        self.system_tasks.clear()
        self.logger.info("Background tasks stopped")
    
    async def _stop_agents(self):
        """Stop all agents."""
        self.logger.info("Stopping agents...")
        
        # Stop worker agents
        for agent in self.worker_agents:
            try:
                await agent.stop()
            except Exception as e:
                self.logger.exception(f"Error stopping worker agent {agent.agent_id}: {e}")
        
        # Stop conductor and auditor agents
        if self.conductor_agent:
            await self.conductor_agent.stop()
        
        if self.auditor_agent:
            await self.auditor_agent.stop()
        
        self.logger.info("All agents stopped")
    
    async def _stop_core_components(self):
        """Stop core system components."""
        self.logger.info("Stopping core components...")
        
        # Stop health monitor
        if self.health_monitor:
            await self.health_monitor.stop()
        
        # Stop memory manager
        if self.memory_manager:
            await self.memory_manager.stop()
        
        # Stop message bus
        if self.message_bus:
            await self.message_bus.stop()
        
        self.logger.info("Core components stopped")
    
    async def _close_database(self):
        """Close database connections."""
        self.logger.info("Closing database...")
        await close_database()
        self.logger.info("Database closed")
    
    # Background Tasks
    
    async def _system_monitoring_loop(self):
        """System monitoring background task."""
        while not self.shutdown_event.is_set():
            try:
                # Monitor system health
                if self.health_monitor:
                    health_summary = self.health_monitor.get_health_summary()
                    if health_summary and health_summary.get("overall_status") == "critical":
                        self.logger.warning("System health is critical")
                
                # Monitor agent health
                await self._monitor_agent_health()
                
                # Sleep before next check
                await asyncio.sleep(60)  # Check every minute
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"System monitoring error: {e}")
                await asyncio.sleep(60)
    
    async def _error_learning_loop(self):
        """Error learning background task."""
        while not self.shutdown_event.is_set():
            try:
                # Run error learning
                if self.error_handler:
                    await self.error_handler.learn_from_errors()
                
                # Sleep before next learning cycle
                await asyncio.sleep(3600)  # Learn every hour
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Error learning error: {e}")
                await asyncio.sleep(3600)
    
    async def _health_reporting_loop(self):
        """Health reporting background task."""
        while not self.shutdown_event.is_set():
            try:
                # Generate and log health report
                health_report = await self._generate_health_report()
                self.logger.info(f"System Health Report: {health_report}")
                
                # Sleep before next report
                await asyncio.sleep(1800)  # Report every 30 minutes
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Health reporting error: {e}")
                await asyncio.sleep(1800)
    
    async def _monitor_agent_health(self):
        """Monitor the health of all agents."""
        try:
            # Check conductor agent
            if self.conductor_agent and not self.conductor_agent.is_healthy():
                self.logger.warning("Conductor agent is unhealthy")
            
            # Check auditor agent
            if self.auditor_agent and not self.auditor_agent.is_healthy():
                self.logger.warning("Auditor agent is unhealthy")
            
            # Check worker agents
            unhealthy_workers = []
            for agent in self.worker_agents:
                if not agent.is_healthy():
                    unhealthy_workers.append(agent.agent_id)
            
            if unhealthy_workers:
                self.logger.warning(f"Unhealthy worker agents: {unhealthy_workers}")
        
        except Exception as e:
            self.logger.exception(f"Agent health monitoring failed: {e}")
    
    async def _generate_health_report(self) -> Dict[str, Any]:
        """Generate comprehensive health report."""
        try:
            report = {
                "timestamp": datetime.utcnow().isoformat(),
                "system_state": self.state,
                "uptime_seconds": (datetime.utcnow() - self.start_time).total_seconds() if self.start_time else 0,
                "components": {},
                "agents": {},
                "performance": {},
            }
            
            # Component health
            if self.message_bus:
                report["components"]["message_bus"] = {
                    "status": "healthy" if self.message_bus.is_connected() else "unhealthy",
                    "connections": len(self.message_bus.connections) if hasattr(self.message_bus, 'connections') else 0,
                }
            
            if self.memory_manager:
                memory_stats = await self.memory_manager.get_memory_statistics()
                report["components"]["memory_manager"] = {
                    "status": "healthy",
                    "statistics": memory_stats,
                }
            
            if self.health_monitor:
                health_summary = self.health_monitor.get_health_summary()
                report["components"]["health_monitor"] = {
                    "status": health_summary.get("overall_status", "unknown") if health_summary else "unknown",
                    "health_checks": len(self.health_monitor.health_checks),
                }
            
            # Agent health
            if self.conductor_agent:
                report["agents"]["conductor"] = {
                    "status": "healthy" if self.conductor_agent.is_healthy() else "unhealthy",
                    "tasks_processed": getattr(self.conductor_agent, 'tasks_processed', 0),
                }
            
            if self.auditor_agent:
                report["agents"]["auditor"] = {
                    "status": "healthy" if self.auditor_agent.is_healthy() else "unhealthy",
                    "health_status": self.auditor_agent.get_current_health_status(),
                }
            
            # Worker agent summary
            healthy_workers = sum(1 for agent in self.worker_agents if agent.is_healthy())
            report["agents"]["workers"] = {
                "total": len(self.worker_agents),
                "healthy": healthy_workers,
                "unhealthy": len(self.worker_agents) - healthy_workers,
            }
            
            # Performance metrics
            if self.health_monitor:
                perf_stats = self.health_monitor.get_performance_statistics()
                report["performance"] = perf_stats
            
            return report
        
        except Exception as e:
            self.logger.exception(f"Health report generation failed: {e}")
            return {"error": str(e), "timestamp": datetime.utcnow().isoformat()}
    
    # Public API Methods
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status."""
        return {
            "state": self.state,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "uptime_seconds": (datetime.utcnow() - self.start_time).total_seconds() if self.start_time else 0,
            "components": {
                "message_bus": self.message_bus is not None,
                "memory_manager": self.memory_manager is not None,
                "error_handler": self.error_handler is not None,
                "health_monitor": self.health_monitor is not None,
            },
            "agents": {
                "conductor": self.conductor_agent is not None,
                "auditor": self.auditor_agent is not None,
                "workers": len(self.worker_agents),
            },
            "background_tasks": len(self.system_tasks),
        }
    
    def is_running(self) -> bool:
        """Check if the system is running."""
        return self.state == SystemState.RUNNING
    
    def is_healthy(self) -> bool:
        """Check if the system is healthy."""
        if not self.is_running():
            return False
        
        # Check health monitor status
        if self.health_monitor:
            health_summary = self.health_monitor.get_health_summary()
            if health_summary and health_summary.get("overall_status") == "critical":
                return False
        
        return True
    
    async def execute_task(self, task_data: Dict[str, Any]) -> str:
        """Execute a task through the system."""
        if not self.is_running():
            raise RuntimeError("System is not running")
        
        if not self.conductor_agent:
            raise RuntimeError("Conductor agent not available")
        
        # Submit task to conductor
        task_id = await self.conductor_agent.submit_task(task_data)
        return task_id
    
    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Get the status of a task."""
        if not self.conductor_agent:
            raise RuntimeError("Conductor agent not available")
        
        return await self.conductor_agent.get_task_status(task_id)
    
    async def get_system_health(self) -> Dict[str, Any]:
        """Get comprehensive system health information."""
        if not self.health_monitor:
            return {"error": "Health monitor not available"}
        
        return self.health_monitor.get_health_summary() or {}
    
    async def get_error_statistics(self) -> Dict[str, Any]:
        """Get error handling statistics."""
        if not self.error_handler:
            return {"error": "Error handler not available"}
        
        return self.error_handler.get_error_statistics()
    
    async def get_memory_statistics(self) -> Dict[str, Any]:
        """Get memory system statistics."""
        if not self.memory_manager:
            return {"error": "Memory manager not available"}
        
        return await self.memory_manager.get_memory_statistics()
    
    async def run_health_check(self, check_name: Optional[str] = None) -> Dict[str, Any]:
        """Run health checks manually."""
        if not self.health_monitor:
            return {"error": "Health monitor not available"}
        
        if check_name:
            return await self.health_monitor.run_health_check(check_name)
        else:
            return await self.health_monitor.run_all_health_checks()
    
    async def wait_for_shutdown(self):
        """Wait for system shutdown signal."""
        await self.shutdown_event.wait()


# Global system manager instance
system_manager = None


def get_system_manager() -> Optional[SystemManager]:
    """Get global system manager instance."""
    return system_manager


def create_system_manager() -> SystemManager:
    """Create and set global system manager instance."""
    global system_manager
    system_manager = SystemManager()
    return system_manager

