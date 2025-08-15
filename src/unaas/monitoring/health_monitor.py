"""
Comprehensive Health Monitoring System for UNAAS.

This module provides real-time health monitoring, performance tracking,
and predictive analytics for the entire UNAAS system.
"""

import asyncio
import json
import psutil
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable
from uuid import uuid4

from ..core.config import get_settings
from ..core.database import get_async_db_session, Task as TaskModel, Agent as AgentModel
from ..core.exceptions import HealthMonitoringError, SystemHealthError
from ..core.logging import get_logger, performance_monitor
from ..memory.manager import MemoryManager


class HealthStatus:
    """Health status constants."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class MetricType:
    """Metric type constants."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"


class HealthMetric:
    """Health metric model."""
    
    def __init__(
        self,
        name: str,
        value: float,
        metric_type: str = MetricType.GAUGE,
        unit: str = "",
        tags: Optional[Dict[str, str]] = None,
        timestamp: Optional[datetime] = None,
    ):
        self.name = name
        self.value = value
        self.metric_type = metric_type
        self.unit = unit
        self.tags = tags or {}
        self.timestamp = timestamp or datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "name": self.name,
            "value": self.value,
            "metric_type": self.metric_type,
            "unit": self.unit,
            "tags": self.tags,
            "timestamp": self.timestamp.isoformat(),
        }


class HealthCheck:
    """Health check definition."""
    
    def __init__(
        self,
        name: str,
        description: str,
        check_function: Callable,
        interval: int = 60,
        timeout: int = 30,
        critical: bool = False,
        tags: Optional[Dict[str, str]] = None,
    ):
        self.name = name
        self.description = description
        self.check_function = check_function
        self.interval = interval
        self.timeout = timeout
        self.critical = critical
        self.tags = tags or {}
        
        # Status tracking
        self.last_check = None
        self.last_status = HealthStatus.UNKNOWN
        self.last_duration = 0.0
        self.consecutive_failures = 0
        self.total_checks = 0
        self.total_failures = 0
    
    async def execute(self) -> Dict[str, Any]:
        """Execute the health check."""
        start_time = time.time()
        self.total_checks += 1
        
        try:
            result = await asyncio.wait_for(
                self.check_function(),
                timeout=self.timeout
            )
            
            self.last_duration = time.time() - start_time
            self.last_check = datetime.utcnow()
            
            if result.get("healthy", False):
                self.last_status = HealthStatus.HEALTHY
                self.consecutive_failures = 0
            else:
                self.last_status = HealthStatus.CRITICAL if self.critical else HealthStatus.WARNING
                self.consecutive_failures += 1
                self.total_failures += 1
            
            return {
                "name": self.name,
                "status": self.last_status,
                "duration": self.last_duration,
                "timestamp": self.last_check.isoformat(),
                "details": result,
                "consecutive_failures": self.consecutive_failures,
            }
        
        except asyncio.TimeoutError:
            self.last_duration = time.time() - start_time
            self.last_check = datetime.utcnow()
            self.last_status = HealthStatus.CRITICAL
            self.consecutive_failures += 1
            self.total_failures += 1
            
            return {
                "name": self.name,
                "status": self.last_status,
                "duration": self.last_duration,
                "timestamp": self.last_check.isoformat(),
                "details": {"error": "Health check timeout"},
                "consecutive_failures": self.consecutive_failures,
            }
        
        except Exception as e:
            self.last_duration = time.time() - start_time
            self.last_check = datetime.utcnow()
            self.last_status = HealthStatus.CRITICAL
            self.consecutive_failures += 1
            self.total_failures += 1
            
            return {
                "name": self.name,
                "status": self.last_status,
                "duration": self.last_duration,
                "timestamp": self.last_check.isoformat(),
                "details": {"error": str(e)},
                "consecutive_failures": self.consecutive_failures,
            }
    
    def get_success_rate(self) -> float:
        """Get success rate of this health check."""
        if self.total_checks == 0:
            return 1.0
        return (self.total_checks - self.total_failures) / self.total_checks
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "name": self.name,
            "description": self.description,
            "interval": self.interval,
            "timeout": self.timeout,
            "critical": self.critical,
            "tags": self.tags,
            "last_check": self.last_check.isoformat() if self.last_check else None,
            "last_status": self.last_status,
            "last_duration": self.last_duration,
            "consecutive_failures": self.consecutive_failures,
            "total_checks": self.total_checks,
            "total_failures": self.total_failures,
            "success_rate": self.get_success_rate(),
        }


class PerformanceTracker:
    """Performance tracking and analytics."""
    
    def __init__(self, max_history: int = 1000):
        self.max_history = max_history
        self.metrics_history: List[HealthMetric] = []
        self.performance_data: Dict[str, List[float]] = {}
        self.logger = get_logger(__name__)
    
    def record_metric(self, metric: HealthMetric):
        """Record a performance metric."""
        self.metrics_history.append(metric)
        
        # Maintain history size
        if len(self.metrics_history) > self.max_history:
            self.metrics_history = self.metrics_history[-self.max_history:]
        
        # Update performance data
        if metric.name not in self.performance_data:
            self.performance_data[metric.name] = []
        
        self.performance_data[metric.name].append(metric.value)
        
        # Maintain performance data size
        if len(self.performance_data[metric.name]) > self.max_history:
            self.performance_data[metric.name] = self.performance_data[metric.name][-self.max_history:]
    
    def get_metric_statistics(self, metric_name: str) -> Dict[str, Any]:
        """Get statistics for a specific metric."""
        if metric_name not in self.performance_data:
            return {}
        
        values = self.performance_data[metric_name]
        if not values:
            return {}
        
        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "average": sum(values) / len(values),
            "latest": values[-1],
            "trend": self._calculate_trend(values),
        }
    
    def _calculate_trend(self, values: List[float]) -> str:
        """Calculate trend direction for values."""
        if len(values) < 2:
            return "stable"
        
        # Simple trend calculation using first and last quartiles
        quarter_size = len(values) // 4
        if quarter_size < 1:
            return "stable"
        
        first_quarter = sum(values[:quarter_size]) / quarter_size
        last_quarter = sum(values[-quarter_size:]) / quarter_size
        
        change_percent = (last_quarter - first_quarter) / first_quarter * 100
        
        if change_percent > 10:
            return "increasing"
        elif change_percent < -10:
            return "decreasing"
        else:
            return "stable"
    
    def get_all_statistics(self) -> Dict[str, Any]:
        """Get statistics for all metrics."""
        return {
            metric_name: self.get_metric_statistics(metric_name)
            for metric_name in self.performance_data.keys()
        }


class HealthMonitor:
    """
    Comprehensive health monitoring system.
    
    Provides real-time monitoring of system health, performance tracking,
    and predictive analytics for the UNAAS system.
    """
    
    def __init__(self, memory_manager: Optional[MemoryManager] = None):
        self.memory_manager = memory_manager
        self.logger = get_logger(__name__)
        self.settings = get_settings()
        
        # Health checks
        self.health_checks: Dict[str, HealthCheck] = {}
        self._initialize_default_health_checks()
        
        # Performance tracking
        self.performance_tracker = PerformanceTracker()
        
        # System metrics
        self.system_metrics: Dict[str, HealthMetric] = {}
        
        # Monitoring state
        self.monitoring_active = False
        self.last_health_summary = None
        
        # Background tasks
        self.monitoring_task: Optional[asyncio.Task] = None
        self.metrics_task: Optional[asyncio.Task] = None
        self.shutdown_event = asyncio.Event()
        
        # Alerting
        self.alert_callbacks: List[Callable] = []
        self.alert_history: List[Dict[str, Any]] = []
    
    def _initialize_default_health_checks(self):
        """Initialize default health checks."""
        checks = [
            HealthCheck(
                name="database_connectivity",
                description="Check database connection",
                check_function=self._check_database_connectivity,
                interval=30,
                critical=True,
                tags={"component": "database"}
            ),
            HealthCheck(
                name="memory_usage",
                description="Check system memory usage",
                check_function=self._check_memory_usage,
                interval=60,
                critical=False,
                tags={"component": "system"}
            ),
            HealthCheck(
                name="disk_space",
                description="Check available disk space",
                check_function=self._check_disk_space,
                interval=300,  # 5 minutes
                critical=True,
                tags={"component": "system"}
            ),
            HealthCheck(
                name="task_processing",
                description="Check task processing health",
                check_function=self._check_task_processing,
                interval=60,
                critical=True,
                tags={"component": "tasks"}
            ),
            HealthCheck(
                name="agent_health",
                description="Check agent health status",
                check_function=self._check_agent_health,
                interval=120,
                critical=True,
                tags={"component": "agents"}
            ),
            HealthCheck(
                name="error_rate",
                description="Check system error rate",
                check_function=self._check_error_rate,
                interval=60,
                critical=False,
                tags={"component": "errors"}
            ),
        ]
        
        for check in checks:
            self.health_checks[check.name] = check
    
    async def start(self):
        """Start the health monitoring system."""
        self.monitoring_active = True
        
        # Start background tasks
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        self.metrics_task = asyncio.create_task(self._metrics_collection_loop())
        
        self.logger.info("Health monitoring started")
    
    async def stop(self):
        """Stop the health monitoring system."""
        self.monitoring_active = False
        self.shutdown_event.set()
        
        # Cancel background tasks
        if self.monitoring_task:
            self.monitoring_task.cancel()
        if self.metrics_task:
            self.metrics_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self.monitoring_task,
            self.metrics_task,
            return_exceptions=True
        )
        
        self.logger.info("Health monitoring stopped")
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        while self.monitoring_active and not self.shutdown_event.is_set():
            try:
                # Execute health checks
                await self._execute_health_checks()
                
                # Generate health summary
                health_summary = await self._generate_health_summary()
                self.last_health_summary = health_summary
                
                # Check for alerts
                await self._check_alerts(health_summary)
                
                # Store health data in memory
                if self.memory_manager:
                    await self._store_health_data(health_summary)
                
                # Sleep before next iteration
                await asyncio.sleep(self.settings.monitoring.health_check_interval)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Health monitoring loop error: {e}")
                await asyncio.sleep(30)  # Brief pause before retry
    
    async def _metrics_collection_loop(self):
        """Metrics collection loop."""
        while self.monitoring_active and not self.shutdown_event.is_set():
            try:
                # Collect system metrics
                await self._collect_system_metrics()
                
                # Sleep before next collection
                await asyncio.sleep(self.settings.monitoring.metrics_collection_interval)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Metrics collection loop error: {e}")
                await asyncio.sleep(60)  # Brief pause before retry
    
    async def _execute_health_checks(self):
        """Execute all health checks."""
        current_time = datetime.utcnow()
        
        # Find checks that need to be executed
        checks_to_run = []
        for check in self.health_checks.values():
            if (check.last_check is None or 
                (current_time - check.last_check).total_seconds() >= check.interval):
                checks_to_run.append(check)
        
        if not checks_to_run:
            return
        
        # Execute checks concurrently
        tasks = [check.execute() for check in checks_to_run]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Log results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.exception(f"Health check {checks_to_run[i].name} failed: {result}")
            else:
                check_name = result.get("name", "unknown")
                status = result.get("status", "unknown")
                duration = result.get("duration", 0)
                
                if status == HealthStatus.HEALTHY:
                    self.logger.debug(f"Health check {check_name}: {status} ({duration:.2f}s)")
                else:
                    self.logger.warning(f"Health check {check_name}: {status} ({duration:.2f}s)")
    
    async def _generate_health_summary(self) -> Dict[str, Any]:
        """Generate comprehensive health summary."""
        summary = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": HealthStatus.HEALTHY,
            "health_checks": {},
            "system_metrics": {},
            "performance_statistics": {},
            "alerts": [],
        }
        
        # Health checks summary
        critical_failures = 0
        warning_failures = 0
        
        for check in self.health_checks.values():
            check_data = check.to_dict()
            summary["health_checks"][check.name] = check_data
            
            if check.last_status == HealthStatus.CRITICAL:
                critical_failures += 1
            elif check.last_status == HealthStatus.WARNING:
                warning_failures += 1
        
        # Determine overall status
        if critical_failures > 0:
            summary["overall_status"] = HealthStatus.CRITICAL
        elif warning_failures > 0:
            summary["overall_status"] = HealthStatus.WARNING
        
        # System metrics summary
        for metric_name, metric in self.system_metrics.items():
            summary["system_metrics"][metric_name] = metric.to_dict()
        
        # Performance statistics
        summary["performance_statistics"] = self.performance_tracker.get_all_statistics()
        
        return summary
    
    async def _check_alerts(self, health_summary: Dict[str, Any]):
        """Check for alert conditions and trigger notifications."""
        alerts = []
        
        # Check for critical health check failures
        for check_name, check_data in health_summary["health_checks"].items():
            if check_data["status"] == HealthStatus.CRITICAL:
                alerts.append({
                    "type": "health_check_failure",
                    "severity": "critical",
                    "message": f"Critical health check failure: {check_name}",
                    "details": check_data,
                    "timestamp": datetime.utcnow().isoformat(),
                })
        
        # Check for performance degradation
        perf_stats = health_summary["performance_statistics"]
        for metric_name, stats in perf_stats.items():
            if stats.get("trend") == "increasing" and "error" in metric_name.lower():
                alerts.append({
                    "type": "performance_degradation",
                    "severity": "warning",
                    "message": f"Increasing error trend detected: {metric_name}",
                    "details": stats,
                    "timestamp": datetime.utcnow().isoformat(),
                })
        
        # Trigger alert callbacks
        for alert in alerts:
            self.alert_history.append(alert)
            
            for callback in self.alert_callbacks:
                try:
                    await callback(alert)
                except Exception as e:
                    self.logger.exception(f"Alert callback failed: {e}")
        
        # Maintain alert history size
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-1000:]
    
    async def _store_health_data(self, health_summary: Dict[str, Any]):
        """Store health data in memory for analysis."""
        try:
            await self.memory_manager.store_episodic_memory(
                task_id=f"health-monitoring-{uuid4()}",
                agent_id="health_monitor",
                episode_type="health_monitoring",
                context={
                    "overall_status": health_summary["overall_status"],
                    "health_checks_count": len(health_summary["health_checks"]),
                    "metrics_count": len(health_summary["system_metrics"]),
                },
                actions=[{"action": "health_monitoring", "summary": health_summary}],
                outcomes={
                    "status": health_summary["overall_status"],
                    "alerts_generated": len(health_summary.get("alerts", [])),
                },
                success=health_summary["overall_status"] in [HealthStatus.HEALTHY, HealthStatus.WARNING],
                metadata={"health_summary": health_summary}
            )
        
        except Exception as e:
            self.logger.exception(f"Failed to store health data: {e}")
    
    async def _collect_system_metrics(self):
        """Collect system-level metrics."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            self._record_metric("system.cpu.usage", cpu_percent, "percent")
            
            # Memory usage
            memory = psutil.virtual_memory()
            self._record_metric("system.memory.usage", memory.percent, "percent")
            self._record_metric("system.memory.available", memory.available, "bytes")
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            self._record_metric("system.disk.usage", disk_percent, "percent")
            self._record_metric("system.disk.free", disk.free, "bytes")
            
            # Network I/O
            network = psutil.net_io_counters()
            self._record_metric("system.network.bytes_sent", network.bytes_sent, "bytes")
            self._record_metric("system.network.bytes_recv", network.bytes_recv, "bytes")
            
            # Process count
            process_count = len(psutil.pids())
            self._record_metric("system.processes.count", process_count, "count")
            
            # Load average (Unix-like systems)
            try:
                load_avg = psutil.getloadavg()
                self._record_metric("system.load.1min", load_avg[0], "load")
                self._record_metric("system.load.5min", load_avg[1], "load")
                self._record_metric("system.load.15min", load_avg[2], "load")
            except AttributeError:
                # getloadavg not available on Windows
                pass
        
        except Exception as e:
            self.logger.exception(f"System metrics collection failed: {e}")
    
    def _record_metric(self, name: str, value: float, unit: str = "", tags: Optional[Dict[str, str]] = None):
        """Record a metric."""
        metric = HealthMetric(
            name=name,
            value=value,
            metric_type=MetricType.GAUGE,
            unit=unit,
            tags=tags or {}
        )
        
        self.system_metrics[name] = metric
        self.performance_tracker.record_metric(metric)
    
    # Health Check Implementations
    
    async def _check_database_connectivity(self) -> Dict[str, Any]:
        """Check database connectivity."""
        try:
            start_time = time.time()
            
            async with get_async_db_session() as session:
                result = await session.execute("SELECT 1")
                await result.fetchone()
            
            response_time = time.time() - start_time
            
            return {
                "healthy": True,
                "response_time": response_time,
                "message": "Database connection successful"
            }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Database connection failed"
            }
    
    async def _check_memory_usage(self) -> Dict[str, Any]:
        """Check system memory usage."""
        try:
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Consider healthy if memory usage is below 80%
            healthy = memory_percent < 80
            
            return {
                "healthy": healthy,
                "memory_percent": memory_percent,
                "memory_available": memory.available,
                "memory_total": memory.total,
                "message": f"Memory usage: {memory_percent:.1f}%"
            }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Memory check failed"
            }
    
    async def _check_disk_space(self) -> Dict[str, Any]:
        """Check available disk space."""
        try:
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            
            # Consider healthy if disk usage is below 90%
            healthy = disk_percent < 90
            
            return {
                "healthy": healthy,
                "disk_percent": disk_percent,
                "disk_free": disk.free,
                "disk_total": disk.total,
                "message": f"Disk usage: {disk_percent:.1f}%"
            }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Disk space check failed"
            }
    
    async def _check_task_processing(self) -> Dict[str, Any]:
        """Check task processing health."""
        try:
            async with get_async_db_session() as session:
                # Count tasks by status
                total_tasks = session.query(TaskModel).count()
                pending_tasks = session.query(TaskModel).filter(TaskModel.status == "pending").count()
                running_tasks = session.query(TaskModel).filter(TaskModel.status == "running").count()
                failed_tasks = session.query(TaskModel).filter(TaskModel.status == "failed").count()
                
                # Check for stuck tasks (running for more than 1 hour)
                cutoff_time = datetime.utcnow() - timedelta(hours=1)
                stuck_tasks = session.query(TaskModel).filter(
                    TaskModel.status == "running",
                    TaskModel.started_at < cutoff_time
                ).count()
                
                # Consider healthy if no stuck tasks and reasonable queue size
                healthy = stuck_tasks == 0 and pending_tasks < 100
                
                return {
                    "healthy": healthy,
                    "total_tasks": total_tasks,
                    "pending_tasks": pending_tasks,
                    "running_tasks": running_tasks,
                    "failed_tasks": failed_tasks,
                    "stuck_tasks": stuck_tasks,
                    "message": f"Tasks: {pending_tasks} pending, {running_tasks} running, {stuck_tasks} stuck"
                }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Task processing check failed"
            }
    
    async def _check_agent_health(self) -> Dict[str, Any]:
        """Check agent health status."""
        try:
            async with get_async_db_session() as session:
                # Count agents by status
                total_agents = session.query(AgentModel).count()
                active_agents = session.query(AgentModel).filter(AgentModel.status == "active").count()
                inactive_agents = session.query(AgentModel).filter(AgentModel.status == "inactive").count()
                failed_agents = session.query(AgentModel).filter(AgentModel.status == "failed").count()
                
                # Check for agents that haven't been seen recently
                cutoff_time = datetime.utcnow() - timedelta(minutes=10)
                stale_agents = session.query(AgentModel).filter(
                    AgentModel.last_seen < cutoff_time,
                    AgentModel.status == "active"
                ).count()
                
                # Consider healthy if most agents are active and none are stale
                healthy = (active_agents / max(1, total_agents)) > 0.8 and stale_agents == 0
                
                return {
                    "healthy": healthy,
                    "total_agents": total_agents,
                    "active_agents": active_agents,
                    "inactive_agents": inactive_agents,
                    "failed_agents": failed_agents,
                    "stale_agents": stale_agents,
                    "message": f"Agents: {active_agents}/{total_agents} active, {stale_agents} stale"
                }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Agent health check failed"
            }
    
    async def _check_error_rate(self) -> Dict[str, Any]:
        """Check system error rate."""
        try:
            # Check error rate over the last hour
            cutoff_time = datetime.utcnow() - timedelta(hours=1)
            
            async with get_async_db_session() as session:
                total_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time
                ).count()
                
                failed_tasks = session.query(TaskModel).filter(
                    TaskModel.created_at >= cutoff_time,
                    TaskModel.status == "failed"
                ).count()
                
                error_rate = failed_tasks / max(1, total_tasks)
                
                # Consider healthy if error rate is below 10%
                healthy = error_rate < 0.1
                
                return {
                    "healthy": healthy,
                    "error_rate": error_rate,
                    "total_tasks": total_tasks,
                    "failed_tasks": failed_tasks,
                    "message": f"Error rate: {error_rate:.1%} ({failed_tasks}/{total_tasks})"
                }
        
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "message": "Error rate check failed"
            }
    
    # Public API Methods
    
    def add_health_check(self, health_check: HealthCheck):
        """Add a new health check."""
        self.health_checks[health_check.name] = health_check
        self.logger.info(f"Added health check: {health_check.name}")
    
    def remove_health_check(self, name: str):
        """Remove a health check."""
        if name in self.health_checks:
            del self.health_checks[name]
            self.logger.info(f"Removed health check: {name}")
    
    def add_alert_callback(self, callback: Callable):
        """Add an alert callback function."""
        self.alert_callbacks.append(callback)
        self.logger.info("Added alert callback")
    
    def get_health_summary(self) -> Optional[Dict[str, Any]]:
        """Get the latest health summary."""
        return self.last_health_summary
    
    def get_health_checks(self) -> List[Dict[str, Any]]:
        """Get all health checks."""
        return [check.to_dict() for check in self.health_checks.values()]
    
    def get_system_metrics(self) -> List[Dict[str, Any]]:
        """Get current system metrics."""
        return [metric.to_dict() for metric in self.system_metrics.values()]
    
    def get_performance_statistics(self) -> Dict[str, Any]:
        """Get performance statistics."""
        return self.performance_tracker.get_all_statistics()
    
    def get_alert_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get alert history."""
        return self.alert_history[-limit:]
    
    @performance_monitor("health_check_execution")
    async def run_health_check(self, name: str) -> Dict[str, Any]:
        """Run a specific health check manually."""
        if name not in self.health_checks:
            raise HealthMonitoringError(f"Health check not found: {name}")
        
        check = self.health_checks[name]
        return await check.execute()
    
    async def run_all_health_checks(self) -> Dict[str, Any]:
        """Run all health checks manually."""
        results = {}
        
        for name, check in self.health_checks.items():
            try:
                results[name] = await check.execute()
            except Exception as e:
                results[name] = {
                    "name": name,
                    "status": HealthStatus.CRITICAL,
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat(),
                }
        
        return results


# Global health monitor instance
health_monitor = None


def get_health_monitor() -> Optional[HealthMonitor]:
    """Get global health monitor instance."""
    return health_monitor


def set_health_monitor(monitor: HealthMonitor):
    """Set global health monitor instance."""
    global health_monitor
    health_monitor = monitor

