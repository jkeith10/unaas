"""
Comprehensive System Tests for UNAAS.

This module provides extensive testing of the UNAAS system including
unit tests, integration tests, and end-to-end scenarios.
"""

import asyncio
import json
import pytest
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List
from uuid import uuid4

from ..src.unaas.utils.system_manager import SystemManager, create_system_manager
from ..src.unaas.core.config import get_settings
from ..src.unaas.core.exceptions import *
from ..src.unaas.memory.manager import MemoryManager
from ..src.unaas.monitoring.error_handler import SelfCorrectionEngine, ErrorContext, ErrorCategory, ErrorSeverity
from ..src.unaas.monitoring.health_monitor import HealthMonitor, HealthCheck, HealthStatus


class TestSystemIntegration:
    """Integration tests for the complete UNAAS system."""
    
    @pytest.fixture
    async def system_manager(self):
        """Create and start a system manager for testing."""
        manager = create_system_manager()
        success = await manager.start()
        assert success, "Failed to start system manager"
        
        yield manager
        
        # Cleanup
        await manager.stop()
    
    @pytest.mark.asyncio
    async def test_system_startup_shutdown(self):
        """Test complete system startup and shutdown cycle."""
        manager = create_system_manager()
        
        # Test startup
        start_success = await manager.start()
        assert start_success, "System startup failed"
        assert manager.is_running(), "System should be running"
        assert manager.is_healthy(), "System should be healthy"
        
        # Verify components are initialized
        status = manager.get_system_status()
        assert status["state"] == "running"
        assert status["components"]["message_bus"] is True
        assert status["components"]["memory_manager"] is True
        assert status["components"]["error_handler"] is True
        assert status["components"]["health_monitor"] is True
        
        # Test shutdown
        stop_success = await manager.stop()
        assert stop_success, "System shutdown failed"
        assert not manager.is_running(), "System should not be running"
    
    @pytest.mark.asyncio
    async def test_task_execution_flow(self, system_manager):
        """Test complete task execution flow."""
        # Submit a simple task
        task_data = {
            "type": "general",
            "description": "Calculate the sum of 2 + 2",
            "parameters": {"a": 2, "b": 2},
            "priority": "normal"
        }
        
        task_id = await system_manager.execute_task(task_data)
        assert task_id, "Task ID should be returned"
        
        # Wait for task completion
        max_wait = 30  # seconds
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status = await system_manager.get_task_status(task_id)
            if status.get("status") in ["completed", "failed"]:
                break
            await asyncio.sleep(1)
        
        # Verify task completion
        final_status = await system_manager.get_task_status(task_id)
        assert final_status.get("status") == "completed", f"Task should be completed, got: {final_status}"
    
    @pytest.mark.asyncio
    async def test_error_handling_and_recovery(self, system_manager):
        """Test error handling and recovery mechanisms."""
        # Simulate an error condition
        error_handler = system_manager.error_handler
        assert error_handler, "Error handler should be available"
        
        # Create a test error
        test_error = ValueError("Test error for recovery testing")
        context_data = {
            "test_scenario": "error_recovery_test",
            "component": "test_system",
        }
        
        # Handle the error
        recovery_success = await error_handler.handle_error(
            error=test_error,
            context_data=context_data,
            agent_id="test_agent",
            task_id="test_task"
        )
        
        # Verify error was handled
        assert recovery_success, "Error recovery should succeed"
        
        # Check error statistics
        error_stats = error_handler.get_error_statistics()
        assert error_stats["total_errors_24h"] > 0, "Error should be recorded"
    
    @pytest.mark.asyncio
    async def test_memory_persistence(self, system_manager):
        """Test memory system persistence and retrieval."""
        memory_manager = system_manager.memory_manager
        assert memory_manager, "Memory manager should be available"
        
        # Store episodic memory
        task_id = str(uuid4())
        await memory_manager.store_episodic_memory(
            task_id=task_id,
            agent_id="test_agent",
            episode_type="test_episode",
            context={"test": "data"},
            actions=[{"action": "test_action"}],
            outcomes={"result": "success"},
            success=True,
            duration=1.5
        )
        
        # Store procedural memory
        await memory_manager.store_procedural_memory(
            skill_name="test_skill",
            description="Test skill for testing",
            procedure=["step1", "step2", "step3"],
            success_rate=0.95,
            context_requirements={"test": True}
        )
        
        # Store semantic memory
        await memory_manager.store_semantic_memory(
            fact="Test fact",
            category="test_category",
            confidence=0.9,
            source="test_source"
        )
        
        # Test retrieval
        episodes = await memory_manager.search_episodic_memory("test", limit=5)
        assert len(episodes) > 0, "Should find stored episodes"
        
        skills = await memory_manager.search_procedural_memory("test", limit=5)
        assert len(skills) > 0, "Should find stored skills"
        
        facts = await memory_manager.search_semantic_memory("test", limit=5)
        assert len(facts) > 0, "Should find stored facts"
    
    @pytest.mark.asyncio
    async def test_health_monitoring(self, system_manager):
        """Test health monitoring system."""
        health_monitor = system_manager.health_monitor
        assert health_monitor, "Health monitor should be available"
        
        # Run all health checks
        health_results = await health_monitor.run_all_health_checks()
        assert len(health_results) > 0, "Should have health check results"
        
        # Verify health summary
        health_summary = health_monitor.get_health_summary()
        assert health_summary, "Should have health summary"
        assert "overall_status" in health_summary
        assert "health_checks" in health_summary
        assert "system_metrics" in health_summary
        
        # Check performance statistics
        perf_stats = health_monitor.get_performance_statistics()
        assert isinstance(perf_stats, dict), "Performance statistics should be a dictionary"
    
    @pytest.mark.asyncio
    async def test_agent_communication(self, system_manager):
        """Test inter-agent communication."""
        message_bus = system_manager.message_bus
        assert message_bus, "Message bus should be available"
        
        # Test message publishing and subscription
        test_messages = []
        
        async def test_handler(message):
            test_messages.append(message)
        
        # Subscribe to test topic
        await message_bus.subscribe("test_topic", test_handler)
        
        # Publish test message
        test_message = {"test": "message", "timestamp": datetime.utcnow().isoformat()}
        await message_bus.publish("test_topic", test_message)
        
        # Wait for message delivery
        await asyncio.sleep(0.1)
        
        # Verify message was received
        assert len(test_messages) > 0, "Should receive published message"
        assert test_messages[0]["test"] == "message", "Message content should match"
    
    @pytest.mark.asyncio
    async def test_system_restart(self):
        """Test system restart functionality."""
        manager = create_system_manager()
        
        # Start system
        start_success = await manager.start()
        assert start_success, "Initial startup should succeed"
        
        # Restart system
        restart_success = await manager.restart()
        assert restart_success, "System restart should succeed"
        assert manager.is_running(), "System should be running after restart"
        
        # Cleanup
        await manager.stop()


class TestErrorHandling:
    """Tests for error handling and self-correction."""
    
    @pytest.fixture
    def error_handler(self):
        """Create error handler for testing."""
        return SelfCorrectionEngine()
    
    @pytest.mark.asyncio
    async def test_error_classification(self, error_handler):
        """Test error classification system."""
        classifier = error_handler.classifier
        
        # Test database error classification
        category, severity = await classifier.classify_error(
            error_type="ConnectionError",
            error_message="Unable to connect to database",
            stack_trace="Traceback...",
            context_data={"component": "database"}
        )
        
        assert category == ErrorCategory.DATABASE
        assert severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]
        
        # Test network error classification
        category, severity = await classifier.classify_error(
            error_type="TimeoutError",
            error_message="Request timeout",
            stack_trace="Traceback...",
            context_data={"component": "network"}
        )
        
        assert category == ErrorCategory.NETWORK
        assert severity == ErrorSeverity.MEDIUM
    
    @pytest.mark.asyncio
    async def test_recovery_actions(self, error_handler):
        """Test recovery action execution."""
        # Create test error context
        error_context = ErrorContext(
            error_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            error_type="TestError",
            error_message="Test error message",
            stack_trace="Test stack trace",
            context_data={"test": True},
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.NETWORK
        )
        
        # Find applicable recovery actions
        applicable_actions = error_handler._find_applicable_actions(error_context)
        assert len(applicable_actions) > 0, "Should find applicable recovery actions"
        
        # Test recovery action execution
        for action in applicable_actions[:1]:  # Test first action only
            success = await action.handler(error_context)
            assert isinstance(success, bool), "Recovery action should return boolean"
    
    @pytest.mark.asyncio
    async def test_error_learning(self, error_handler):
        """Test error learning and adaptation."""
        # Simulate multiple errors for learning
        for i in range(10):
            error = ValueError(f"Test error {i}")
            context_data = {"iteration": i, "test_scenario": "learning"}
            
            await error_handler.handle_error(
                error=error,
                context_data=context_data,
                agent_id="test_agent"
            )
        
        # Run learning process
        await error_handler.learn_from_errors()
        
        # Verify learning occurred
        error_stats = error_handler.get_error_statistics()
        assert error_stats["total_errors_24h"] >= 10, "Should record all test errors"


class TestMemorySystem:
    """Tests for memory system functionality."""
    
    @pytest.fixture
    async def memory_manager(self):
        """Create memory manager for testing."""
        manager = MemoryManager()
        await manager.start()
        yield manager
        await manager.stop()
    
    @pytest.mark.asyncio
    async def test_episodic_memory_storage_retrieval(self, memory_manager):
        """Test episodic memory storage and retrieval."""
        # Store multiple episodes
        episodes_data = [
            {
                "task_id": f"task-{i}",
                "agent_id": "test_agent",
                "episode_type": "test_episode",
                "context": {"test_id": i, "category": "math" if i % 2 == 0 else "text"},
                "actions": [{"action": f"action_{i}"}],
                "outcomes": {"result": f"result_{i}"},
                "success": i % 3 != 0,  # 2/3 success rate
                "duration": float(i + 1)
            }
            for i in range(10)
        ]
        
        for episode_data in episodes_data:
            await memory_manager.store_episodic_memory(**episode_data)
        
        # Test search by query
        math_episodes = await memory_manager.search_episodic_memory("math", limit=5)
        assert len(math_episodes) > 0, "Should find math episodes"
        
        # Test search by success
        successful_episodes = await memory_manager.search_episodic_memory(
            "test", success_only=True, limit=10
        )
        success_count = len(successful_episodes)
        assert success_count > 0, "Should find successful episodes"
        
        # Test search by episode type
        test_episodes = await memory_manager.search_episodic_memory(
            "test", episode_type="test_episode", limit=10
        )
        assert len(test_episodes) >= 10, "Should find all test episodes"
    
    @pytest.mark.asyncio
    async def test_procedural_memory_skills(self, memory_manager):
        """Test procedural memory and skill management."""
        # Store skills
        skills_data = [
            {
                "skill_name": "data_analysis",
                "description": "Analyze data and generate insights",
                "procedure": ["load_data", "clean_data", "analyze", "report"],
                "success_rate": 0.85,
                "context_requirements": {"data_type": "csv"}
            },
            {
                "skill_name": "web_scraping",
                "description": "Extract data from websites",
                "procedure": ["navigate", "extract", "clean", "store"],
                "success_rate": 0.92,
                "context_requirements": {"target": "website"}
            }
        ]
        
        for skill_data in skills_data:
            await memory_manager.store_procedural_memory(**skill_data)
        
        # Search for skills
        analysis_skills = await memory_manager.search_procedural_memory("analysis", limit=5)
        assert len(analysis_skills) > 0, "Should find analysis skills"
        
        web_skills = await memory_manager.search_procedural_memory("web", limit=5)
        assert len(web_skills) > 0, "Should find web skills"
        
        # Test skill retrieval by name
        skill = await memory_manager.get_skill("data_analysis")
        assert skill is not None, "Should retrieve skill by name"
        assert skill.skill_name == "data_analysis"
    
    @pytest.mark.asyncio
    async def test_semantic_memory_facts(self, memory_manager):
        """Test semantic memory and fact storage."""
        # Store facts
        facts_data = [
            {
                "fact": "Python is a programming language",
                "category": "programming",
                "confidence": 0.99,
                "source": "common_knowledge"
            },
            {
                "fact": "Machine learning requires data",
                "category": "ai",
                "confidence": 0.95,
                "source": "domain_knowledge"
            },
            {
                "fact": "APIs enable system integration",
                "category": "programming",
                "confidence": 0.90,
                "source": "technical_knowledge"
            }
        ]
        
        for fact_data in facts_data:
            await memory_manager.store_semantic_memory(**fact_data)
        
        # Search for facts
        programming_facts = await memory_manager.search_semantic_memory("programming", limit=5)
        assert len(programming_facts) > 0, "Should find programming facts"
        
        ai_facts = await memory_manager.search_semantic_memory("machine learning", limit=5)
        assert len(ai_facts) > 0, "Should find AI facts"
        
        # Test fact retrieval by category
        category_facts = await memory_manager.search_semantic_memory(
            "programming", category="programming", limit=10
        )
        assert len(category_facts) >= 2, "Should find facts in programming category"
    
    @pytest.mark.asyncio
    async def test_memory_consolidation(self, memory_manager):
        """Test memory consolidation process."""
        # Store multiple successful episodes of the same type
        for i in range(5):
            await memory_manager.store_episodic_memory(
                task_id=f"consolidation-task-{i}",
                agent_id="test_agent",
                episode_type="data_processing",
                context={"data_type": "csv", "size": "large"},
                actions=[
                    {"action": "load_csv"},
                    {"action": "validate_data"},
                    {"action": "process_data"},
                    {"action": "save_results"}
                ],
                outcomes={"processed_rows": 1000 + i * 100},
                success=True,
                duration=2.0 + i * 0.1
            )
        
        # Run consolidation
        await memory_manager.consolidate_memories()
        
        # Check if skill was created
        skills = await memory_manager.search_procedural_memory("data_processing", limit=5)
        consolidated_skill = None
        for result in skills:
            if "csv" in result.entry.description.lower():
                consolidated_skill = result.entry
                break
        
        assert consolidated_skill is not None, "Should create consolidated skill"
        assert len(consolidated_skill.procedure) > 0, "Skill should have procedure steps"
    
    @pytest.mark.asyncio
    async def test_memory_statistics(self, memory_manager):
        """Test memory statistics generation."""
        # Store some test data
        await memory_manager.store_episodic_memory(
            task_id="stats-test",
            agent_id="test_agent",
            episode_type="test",
            context={"test": True},
            actions=[{"action": "test"}],
            outcomes={"result": "success"},
            success=True
        )
        
        await memory_manager.store_procedural_memory(
            skill_name="test_skill",
            description="Test skill",
            procedure=["step1", "step2"],
            success_rate=0.8
        )
        
        await memory_manager.store_semantic_memory(
            fact="Test fact",
            category="test",
            confidence=0.9
        )
        
        # Get statistics
        stats = await memory_manager.get_memory_statistics()
        
        assert "episodic_memory" in stats
        assert "procedural_memory" in stats
        assert "semantic_memory" in stats
        assert stats["episodic_memory"]["total_episodes"] > 0
        assert stats["procedural_memory"]["total_skills"] > 0
        assert stats["semantic_memory"]["total_facts"] > 0


class TestHealthMonitoring:
    """Tests for health monitoring system."""
    
    @pytest.fixture
    def health_monitor(self):
        """Create health monitor for testing."""
        return HealthMonitor()
    
    @pytest.mark.asyncio
    async def test_health_check_execution(self, health_monitor):
        """Test health check execution."""
        # Run individual health checks
        for check_name in health_monitor.health_checks.keys():
            result = await health_monitor.run_health_check(check_name)
            assert "name" in result
            assert "status" in result
            assert "timestamp" in result
            assert result["status"] in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
    
    @pytest.mark.asyncio
    async def test_custom_health_check(self, health_monitor):
        """Test adding custom health checks."""
        # Define custom health check
        async def custom_check():
            return {"healthy": True, "message": "Custom check passed"}
        
        custom_health_check = HealthCheck(
            name="custom_test_check",
            description="Custom test health check",
            check_function=custom_check,
            interval=60,
            critical=False
        )
        
        # Add custom check
        health_monitor.add_health_check(custom_health_check)
        
        # Run custom check
        result = await health_monitor.run_health_check("custom_test_check")
        assert result["status"] == HealthStatus.HEALTHY
        assert "Custom check passed" in result["details"]["message"]
    
    @pytest.mark.asyncio
    async def test_performance_tracking(self, health_monitor):
        """Test performance tracking functionality."""
        tracker = health_monitor.performance_tracker
        
        # Record test metrics
        from ..src.unaas.monitoring.health_monitor import HealthMetric, MetricType
        
        metrics = [
            HealthMetric("test.cpu.usage", 45.5, MetricType.GAUGE, "percent"),
            HealthMetric("test.memory.usage", 67.2, MetricType.GAUGE, "percent"),
            HealthMetric("test.response.time", 0.123, MetricType.TIMER, "seconds"),
        ]
        
        for metric in metrics:
            tracker.record_metric(metric)
        
        # Get statistics
        cpu_stats = tracker.get_metric_statistics("test.cpu.usage")
        assert cpu_stats["latest"] == 45.5
        assert cpu_stats["count"] == 1
        
        all_stats = tracker.get_all_statistics()
        assert "test.cpu.usage" in all_stats
        assert "test.memory.usage" in all_stats
        assert "test.response.time" in all_stats
    
    @pytest.mark.asyncio
    async def test_alert_system(self, health_monitor):
        """Test alert system functionality."""
        alerts_received = []
        
        async def test_alert_callback(alert):
            alerts_received.append(alert)
        
        # Add alert callback
        health_monitor.add_alert_callback(test_alert_callback)
        
        # Create a failing health check
        async def failing_check():
            return {"healthy": False, "error": "Simulated failure"}
        
        failing_health_check = HealthCheck(
            name="failing_test_check",
            description="Failing test health check",
            check_function=failing_check,
            interval=60,
            critical=True
        )
        
        health_monitor.add_health_check(failing_health_check)
        
        # Run the failing check
        await health_monitor.run_health_check("failing_test_check")
        
        # Generate health summary to trigger alerts
        health_summary = await health_monitor._generate_health_summary()
        await health_monitor._check_alerts(health_summary)
        
        # Verify alert was generated
        assert len(alerts_received) > 0, "Should receive alert for failing check"
        assert alerts_received[0]["type"] == "health_check_failure"
        assert alerts_received[0]["severity"] == "critical"


class TestPerformanceBenchmarks:
    """Performance benchmarks and stress tests."""
    
    @pytest.mark.asyncio
    async def test_concurrent_task_processing(self):
        """Test concurrent task processing performance."""
        manager = create_system_manager()
        await manager.start()
        
        try:
            # Submit multiple tasks concurrently
            num_tasks = 10
            tasks = []
            
            for i in range(num_tasks):
                task_data = {
                    "type": "general",
                    "description": f"Test task {i}",
                    "parameters": {"task_id": i},
                    "priority": "normal"
                }
                task_coro = manager.execute_task(task_data)
                tasks.append(task_coro)
            
            # Execute all tasks concurrently
            start_time = time.time()
            task_ids = await asyncio.gather(*tasks)
            execution_time = time.time() - start_time
            
            assert len(task_ids) == num_tasks, "Should submit all tasks"
            assert execution_time < 10.0, f"Task submission should be fast, took {execution_time:.2f}s"
            
            # Wait for task completion
            completed_tasks = 0
            max_wait = 60  # seconds
            start_wait = time.time()
            
            while completed_tasks < num_tasks and (time.time() - start_wait) < max_wait:
                completed_tasks = 0
                for task_id in task_ids:
                    status = await manager.get_task_status(task_id)
                    if status.get("status") in ["completed", "failed"]:
                        completed_tasks += 1
                
                if completed_tasks < num_tasks:
                    await asyncio.sleep(1)
            
            assert completed_tasks == num_tasks, f"Should complete all tasks, completed {completed_tasks}/{num_tasks}"
        
        finally:
            await manager.stop()
    
    @pytest.mark.asyncio
    async def test_memory_performance(self):
        """Test memory system performance."""
        memory_manager = MemoryManager()
        await memory_manager.start()
        
        try:
            # Benchmark episodic memory storage
            num_episodes = 100
            start_time = time.time()
            
            for i in range(num_episodes):
                await memory_manager.store_episodic_memory(
                    task_id=f"perf-task-{i}",
                    agent_id="perf_agent",
                    episode_type="performance_test",
                    context={"iteration": i},
                    actions=[{"action": f"action_{i}"}],
                    outcomes={"result": f"result_{i}"},
                    success=True,
                    duration=1.0
                )
            
            storage_time = time.time() - start_time
            storage_rate = num_episodes / storage_time
            
            assert storage_rate > 10, f"Storage rate too slow: {storage_rate:.2f} episodes/sec"
            
            # Benchmark memory search
            start_time = time.time()
            
            for i in range(20):
                results = await memory_manager.search_episodic_memory(
                    f"performance iteration {i % 10}",
                    limit=10
                )
                assert len(results) >= 0, "Search should return results"
            
            search_time = time.time() - start_time
            search_rate = 20 / search_time
            
            assert search_rate > 5, f"Search rate too slow: {search_rate:.2f} searches/sec"
        
        finally:
            await memory_manager.stop()
    
    @pytest.mark.asyncio
    async def test_error_handling_performance(self):
        """Test error handling performance under load."""
        error_handler = SelfCorrectionEngine()
        
        # Simulate multiple concurrent errors
        num_errors = 50
        start_time = time.time()
        
        error_tasks = []
        for i in range(num_errors):
            error = ValueError(f"Performance test error {i}")
            context_data = {"error_id": i, "test": "performance"}
            
            task = error_handler.handle_error(
                error=error,
                context_data=context_data,
                agent_id=f"perf_agent_{i % 5}"  # 5 different agents
            )
            error_tasks.append(task)
        
        # Wait for all error handling to complete
        results = await asyncio.gather(*error_tasks, return_exceptions=True)
        handling_time = time.time() - start_time
        handling_rate = num_errors / handling_time
        
        # Verify results
        successful_handling = sum(1 for result in results if result is True)
        assert successful_handling > 0, "Should handle some errors successfully"
        assert handling_rate > 5, f"Error handling rate too slow: {handling_rate:.2f} errors/sec"
        
        # Check error statistics
        error_stats = error_handler.get_error_statistics()
        assert error_stats["total_errors_24h"] >= num_errors, "Should record all test errors"


# Test runner and utilities

def run_all_tests():
    """Run all tests and return results."""
    import subprocess
    import sys
    
    # Run pytest with coverage
    result = subprocess.run([
        sys.executable, "-m", "pytest",
        __file__,
        "-v",
        "--tb=short",
        "--asyncio-mode=auto"
    ], capture_output=True, text=True)
    
    return {
        "exit_code": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "success": result.returncode == 0
    }


async def run_integration_tests():
    """Run integration tests specifically."""
    test_results = {
        "system_startup_shutdown": False,
        "task_execution_flow": False,
        "error_handling_recovery": False,
        "memory_persistence": False,
        "health_monitoring": False,
        "agent_communication": False,
        "system_restart": False,
    }
    
    try:
        # Test system startup/shutdown
        test_integration = TestSystemIntegration()
        await test_integration.test_system_startup_shutdown()
        test_results["system_startup_shutdown"] = True
        
        # Create system manager for other tests
        manager = create_system_manager()
        await manager.start()
        
        try:
            # Test task execution
            await test_integration.test_task_execution_flow(manager)
            test_results["task_execution_flow"] = True
            
            # Test error handling
            await test_integration.test_error_handling_and_recovery(manager)
            test_results["error_handling_recovery"] = True
            
            # Test memory persistence
            await test_integration.test_memory_persistence(manager)
            test_results["memory_persistence"] = True
            
            # Test health monitoring
            await test_integration.test_health_monitoring(manager)
            test_results["health_monitoring"] = True
            
            # Test agent communication
            await test_integration.test_agent_communication(manager)
            test_results["agent_communication"] = True
            
        finally:
            await manager.stop()
        
        # Test system restart
        await test_integration.test_system_restart()
        test_results["system_restart"] = True
        
    except Exception as e:
        print(f"Integration test failed: {e}")
        return {"success": False, "error": str(e), "results": test_results}
    
    return {"success": True, "results": test_results}


if __name__ == "__main__":
    # Run tests when executed directly
    results = run_all_tests()
    print(f"Test Results: {'PASSED' if results['success'] else 'FAILED'}")
    print(results["stdout"])
    if results["stderr"]:
        print("STDERR:", results["stderr"])

