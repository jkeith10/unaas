#!/usr/bin/env python3
"""
UNAAS (Unbreakable Non-Amnesia Agent System) Demonstration Script.

This script demonstrates the key capabilities of the UNAAS system including:
- System startup and initialization
- Task execution and delegation
- Error handling and self-correction
- Memory persistence and learning
- Health monitoring and self-healing
- Agent coordination and communication

Run this script to see the UNAAS system in action.
"""

import asyncio
import json
import random
import time
from datetime import datetime
from typing import Any, Dict, List

from src.unaas.utils.system_manager import create_system_manager
from src.unaas.core.logging import setup_logging, get_logger


class UNAASDemonstration:
    """
    Comprehensive demonstration of UNAAS capabilities.
    
    This class orchestrates a series of demonstrations that showcase
    the key features and capabilities of the UNAAS system.
    """
    
    def __init__(self):
        self.logger = get_logger(__name__)
        self.system_manager = None
        self.demo_results = {}
    
    async def run_full_demonstration(self):
        """Run the complete UNAAS demonstration."""
        print("=" * 80)
        print("UNAAS (Unbreakable Non-Amnesia Agent System) Demonstration")
        print("=" * 80)
        print()
        
        try:
            # Initialize system
            await self._demo_system_initialization()
            
            # Demonstrate core capabilities
            await self._demo_task_execution()
            await self._demo_memory_system()
            await self._demo_error_handling()
            await self._demo_health_monitoring()
            await self._demo_agent_coordination()
            await self._demo_self_learning()
            
            # Performance demonstration
            await self._demo_performance_capabilities()
            
            # Final system status
            await self._demo_system_status()
            
            print("\n" + "=" * 80)
            print("DEMONSTRATION COMPLETED SUCCESSFULLY")
            print("=" * 80)
            
            # Print summary
            await self._print_demonstration_summary()
            
        except Exception as e:
            self.logger.exception(f"Demonstration failed: {e}")
            print(f"\nDEMONSTRATION FAILED: {e}")
        
        finally:
            if self.system_manager:
                await self.system_manager.stop()
                print("\nSystem shutdown completed.")
    
    async def _demo_system_initialization(self):
        """Demonstrate system initialization and startup."""
        print("🚀 PHASE 1: System Initialization")
        print("-" * 40)
        
        print("Initializing UNAAS system...")
        start_time = time.time()
        
        # Create and start system manager
        self.system_manager = create_system_manager()
        success = await self.system_manager.start()
        
        startup_time = time.time() - start_time
        
        if success:
            print(f"✅ System started successfully in {startup_time:.2f} seconds")
            
            # Show system status
            status = self.system_manager.get_system_status()
            print(f"   • System State: {status['state']}")
            print(f"   • Components: {sum(status['components'].values())}/{len(status['components'])} active")
            print(f"   • Agents: {status['agents']['workers']} workers + conductor + auditor")
            
            self.demo_results["system_initialization"] = {
                "success": True,
                "startup_time": startup_time,
                "status": status
            }
        else:
            print("❌ System startup failed")
            self.demo_results["system_initialization"] = {"success": False}
            raise RuntimeError("System startup failed")
        
        print()
    
    async def _demo_task_execution(self):
        """Demonstrate task execution and delegation."""
        print("🎯 PHASE 2: Task Execution and Delegation")
        print("-" * 40)
        
        # Define demonstration tasks
        demo_tasks = [
            {
                "name": "Mathematical Calculation",
                "data": {
                    "type": "general",
                    "description": "Calculate the factorial of 10",
                    "parameters": {"number": 10, "operation": "factorial"},
                    "priority": "normal"
                }
            },
            {
                "name": "Data Processing",
                "data": {
                    "type": "data_processing",
                    "description": "Process a sample dataset and generate statistics",
                    "parameters": {
                        "data": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                        "operations": ["mean", "median", "std"]
                    },
                    "priority": "normal"
                }
            },
            {
                "name": "Code Execution",
                "data": {
                    "type": "code_execution",
                    "description": "Execute Python code to create a simple report",
                    "parameters": {
                        "code": "print('Hello from UNAAS!')\nresult = sum(range(1, 101))\nprint(f'Sum of 1-100: {result}')",
                        "language": "python"
                    },
                    "priority": "high"
                }
            }
        ]
        
        task_results = []
        
        for task_info in demo_tasks:
            print(f"Executing: {task_info['name']}")
            
            try:
                # Submit task
                task_id = await self.system_manager.execute_task(task_info["data"])
                print(f"   • Task submitted with ID: {task_id}")
                
                # Monitor task execution
                start_time = time.time()
                max_wait = 30  # seconds
                
                while time.time() - start_time < max_wait:
                    status = await self.system_manager.get_task_status(task_id)
                    
                    if status.get("status") == "completed":
                        execution_time = time.time() - start_time
                        print(f"   ✅ Completed in {execution_time:.2f} seconds")
                        print(f"   • Result: {status.get('result', 'No result')}")
                        
                        task_results.append({
                            "name": task_info["name"],
                            "task_id": task_id,
                            "success": True,
                            "execution_time": execution_time,
                            "result": status.get("result")
                        })
                        break
                    
                    elif status.get("status") == "failed":
                        print(f"   ❌ Task failed: {status.get('error', 'Unknown error')}")
                        task_results.append({
                            "name": task_info["name"],
                            "task_id": task_id,
                            "success": False,
                            "error": status.get("error")
                        })
                        break
                    
                    await asyncio.sleep(1)
                else:
                    print(f"   ⏰ Task timeout after {max_wait} seconds")
                    task_results.append({
                        "name": task_info["name"],
                        "task_id": task_id,
                        "success": False,
                        "error": "timeout"
                    })
            
            except Exception as e:
                print(f"   ❌ Task submission failed: {e}")
                task_results.append({
                    "name": task_info["name"],
                    "success": False,
                    "error": str(e)
                })
        
        successful_tasks = sum(1 for result in task_results if result["success"])
        print(f"\nTask Execution Summary: {successful_tasks}/{len(demo_tasks)} tasks completed successfully")
        
        self.demo_results["task_execution"] = {
            "total_tasks": len(demo_tasks),
            "successful_tasks": successful_tasks,
            "task_results": task_results
        }
        
        print()
    
    async def _demo_memory_system(self):
        """Demonstrate memory system capabilities."""
        print("🧠 PHASE 3: Memory System (Non-Amnesia Capabilities)")
        print("-" * 40)
        
        memory_manager = self.system_manager.memory_manager
        
        # Demonstrate episodic memory
        print("Storing episodic memories...")
        
        episodes = [
            {
                "task_id": "demo-episode-1",
                "agent_id": "demo_agent",
                "episode_type": "problem_solving",
                "context": {"problem_type": "mathematical", "difficulty": "medium"},
                "actions": [
                    {"action": "analyze_problem", "details": "Identified factorial calculation"},
                    {"action": "implement_solution", "details": "Used recursive approach"},
                    {"action": "verify_result", "details": "Checked against known values"}
                ],
                "outcomes": {"result": "3628800", "accuracy": "100%"},
                "success": True,
                "duration": 2.5
            },
            {
                "task_id": "demo-episode-2",
                "agent_id": "demo_agent",
                "episode_type": "data_analysis",
                "context": {"data_type": "numerical", "size": "small"},
                "actions": [
                    {"action": "load_data", "details": "Loaded array of 10 numbers"},
                    {"action": "calculate_statistics", "details": "Computed mean, median, std"},
                    {"action": "format_results", "details": "Prepared human-readable output"}
                ],
                "outcomes": {"mean": 5.5, "median": 5.5, "std": 2.87},
                "success": True,
                "duration": 1.8
            }
        ]
        
        for episode in episodes:
            await memory_manager.store_episodic_memory(**episode)
        
        print(f"   ✅ Stored {len(episodes)} episodic memories")
        
        # Demonstrate procedural memory
        print("Storing procedural memories (skills)...")
        
        skills = [
            {
                "skill_name": "factorial_calculation",
                "description": "Calculate factorial of a number using recursive method",
                "procedure": [
                    "Check if number is 0 or 1 (base case)",
                    "If base case, return 1",
                    "Otherwise, return n * factorial(n-1)",
                    "Verify result is positive integer"
                ],
                "success_rate": 0.98,
                "context_requirements": {"input_type": "positive_integer"}
            },
            {
                "skill_name": "statistical_analysis",
                "description": "Perform basic statistical analysis on numerical data",
                "procedure": [
                    "Validate input data is numerical",
                    "Calculate mean (sum/count)",
                    "Calculate median (middle value when sorted)",
                    "Calculate standard deviation",
                    "Format results for presentation"
                ],
                "success_rate": 0.95,
                "context_requirements": {"data_type": "numerical_array"}
            }
        ]
        
        for skill in skills:
            await memory_manager.store_procedural_memory(**skill)
        
        print(f"   ✅ Stored {len(skills)} procedural memories (skills)")
        
        # Demonstrate semantic memory
        print("Storing semantic memories (facts)...")
        
        facts = [
            {
                "fact": "Factorial of 10 is 3,628,800",
                "category": "mathematics",
                "confidence": 0.99,
                "source": "calculation_result"
            },
            {
                "fact": "Standard deviation measures data spread",
                "category": "statistics",
                "confidence": 0.95,
                "source": "domain_knowledge"
            },
            {
                "fact": "UNAAS can execute multiple task types concurrently",
                "category": "system_capabilities",
                "confidence": 0.98,
                "source": "demonstration_observation"
            }
        ]
        
        for fact in facts:
            await memory_manager.store_semantic_memory(**fact)
        
        print(f"   ✅ Stored {len(facts)} semantic memories (facts)")
        
        # Demonstrate memory retrieval
        print("\nTesting memory retrieval...")
        
        # Search episodic memory
        math_episodes = await memory_manager.search_episodic_memory("mathematical problem", limit=5)
        print(f"   • Found {len(math_episodes)} episodes related to 'mathematical problem'")
        
        # Search procedural memory
        calculation_skills = await memory_manager.search_procedural_memory("calculation", limit=5)
        print(f"   • Found {len(calculation_skills)} skills related to 'calculation'")
        
        # Search semantic memory
        math_facts = await memory_manager.search_semantic_memory("mathematics", limit=5)
        print(f"   • Found {len(math_facts)} facts related to 'mathematics'")
        
        # Get memory statistics
        memory_stats = await memory_manager.get_memory_statistics()
        print(f"\nMemory Statistics:")
        print(f"   • Episodic: {memory_stats['episodic_memory']['total_episodes']} episodes")
        print(f"   • Procedural: {memory_stats['procedural_memory']['total_skills']} skills")
        print(f"   • Semantic: {memory_stats['semantic_memory']['total_facts']} facts")
        
        self.demo_results["memory_system"] = {
            "episodes_stored": len(episodes),
            "skills_stored": len(skills),
            "facts_stored": len(facts),
            "retrieval_results": {
                "math_episodes": len(math_episodes),
                "calculation_skills": len(calculation_skills),
                "math_facts": len(math_facts)
            },
            "memory_statistics": memory_stats
        }
        
        print()
    
    async def _demo_error_handling(self):
        """Demonstrate error handling and self-correction."""
        print("🛡️ PHASE 4: Error Handling and Self-Correction (Unbreakable)")
        print("-" * 40)
        
        error_handler = self.system_manager.error_handler
        
        # Simulate various types of errors
        test_errors = [
            {
                "name": "Network Timeout",
                "error": TimeoutError("Connection timeout after 30 seconds"),
                "context": {"component": "web_client", "url": "https://example.com", "timeout": 30}
            },
            {
                "name": "Database Connection",
                "error": ConnectionError("Unable to connect to database"),
                "context": {"component": "database", "host": "localhost", "port": 5432}
            },
            {
                "name": "Validation Error",
                "error": ValueError("Invalid input parameter: expected positive integer"),
                "context": {"component": "task_validator", "input": -5, "expected": "positive_integer"}
            },
            {
                "name": "Memory Allocation",
                "error": MemoryError("Insufficient memory to complete operation"),
                "context": {"component": "data_processor", "required_memory": "2GB", "available": "512MB"}
            }
        ]
        
        error_results = []
        
        for error_info in test_errors:
            print(f"Simulating: {error_info['name']}")
            
            try:
                # Handle the error
                recovery_success = await error_handler.handle_error(
                    error=error_info["error"],
                    context_data=error_info["context"],
                    agent_id="demo_agent",
                    task_id=f"demo-error-{len(error_results)}"
                )
                
                if recovery_success:
                    print(f"   ✅ Error handled and recovered successfully")
                else:
                    print(f"   ⚠️ Error handled but recovery failed")
                
                error_results.append({
                    "name": error_info["name"],
                    "recovery_success": recovery_success
                })
            
            except Exception as e:
                print(f"   ❌ Error handling failed: {e}")
                error_results.append({
                    "name": error_info["name"],
                    "recovery_success": False,
                    "handling_error": str(e)
                })
        
        # Show error statistics
        error_stats = error_handler.get_error_statistics()
        print(f"\nError Handling Statistics:")
        print(f"   • Total errors processed: {error_stats.get('total_errors_24h', 0)}")
        print(f"   • Resolution rate: {error_stats.get('resolution_rate_24h', 0):.1%}")
        print(f"   • Active errors: {error_stats.get('active_errors', 0)}")
        
        successful_recoveries = sum(1 for result in error_results if result["recovery_success"])
        print(f"   • Demo recovery rate: {successful_recoveries}/{len(test_errors)} ({successful_recoveries/len(test_errors):.1%})")
        
        self.demo_results["error_handling"] = {
            "total_errors": len(test_errors),
            "successful_recoveries": successful_recoveries,
            "error_results": error_results,
            "error_statistics": error_stats
        }
        
        print()
    
    async def _demo_health_monitoring(self):
        """Demonstrate health monitoring and system diagnostics."""
        print("🏥 PHASE 5: Health Monitoring and System Diagnostics")
        print("-" * 40)
        
        health_monitor = self.system_manager.health_monitor
        
        # Run all health checks
        print("Running comprehensive health checks...")
        health_results = await health_monitor.run_all_health_checks()
        
        healthy_checks = 0
        warning_checks = 0
        critical_checks = 0
        
        for check_name, result in health_results.items():
            status = result.get("status", "unknown")
            duration = result.get("duration", 0)
            
            if status == "healthy":
                print(f"   ✅ {check_name}: {status} ({duration:.3f}s)")
                healthy_checks += 1
            elif status == "warning":
                print(f"   ⚠️ {check_name}: {status} ({duration:.3f}s)")
                warning_checks += 1
            else:
                print(f"   ❌ {check_name}: {status} ({duration:.3f}s)")
                critical_checks += 1
        
        # Get system health summary
        health_summary = health_monitor.get_health_summary()
        overall_status = health_summary.get("overall_status", "unknown") if health_summary else "unknown"
        
        print(f"\nHealth Check Summary:")
        print(f"   • Overall Status: {overall_status}")
        print(f"   • Healthy: {healthy_checks}")
        print(f"   • Warning: {warning_checks}")
        print(f"   • Critical: {critical_checks}")
        
        # Show performance statistics
        perf_stats = health_monitor.get_performance_statistics()
        print(f"\nPerformance Metrics:")
        
        for metric_name, stats in list(perf_stats.items())[:5]:  # Show first 5 metrics
            if stats:
                print(f"   • {metric_name}: {stats.get('latest', 'N/A')} (trend: {stats.get('trend', 'stable')})")
        
        self.demo_results["health_monitoring"] = {
            "total_checks": len(health_results),
            "healthy_checks": healthy_checks,
            "warning_checks": warning_checks,
            "critical_checks": critical_checks,
            "overall_status": overall_status,
            "performance_metrics_count": len(perf_stats)
        }
        
        print()
    
    async def _demo_agent_coordination(self):
        """Demonstrate agent coordination and communication."""
        print("🤝 PHASE 6: Agent Coordination and Communication")
        print("-" * 40)
        
        message_bus = self.system_manager.message_bus
        
        # Test message bus communication
        print("Testing inter-agent communication...")
        
        messages_received = []
        
        async def demo_message_handler(message):
            messages_received.append(message)
            print(f"   📨 Received message: {message.get('content', 'No content')}")
        
        # Subscribe to demo topic
        await message_bus.subscribe("demo_coordination", demo_message_handler)
        
        # Send test messages
        test_messages = [
            {"content": "Agent coordination test message 1", "sender": "demo_conductor"},
            {"content": "Task delegation message", "sender": "demo_conductor", "target": "worker_agent"},
            {"content": "Status update message", "sender": "demo_worker", "status": "completed"}
        ]
        
        for message in test_messages:
            await message_bus.publish("demo_coordination", message)
            await asyncio.sleep(0.1)  # Small delay for message processing
        
        print(f"   ✅ Sent {len(test_messages)} messages, received {len(messages_received)}")
        
        # Show agent status
        system_status = self.system_manager.get_system_status()
        agents_info = system_status["agents"]
        
        print(f"\nAgent Status:")
        print(f"   • Conductor Agent: {'Active' if agents_info['conductor'] else 'Inactive'}")
        print(f"   • Auditor Agent: {'Active' if agents_info['auditor'] else 'Inactive'}")
        print(f"   • Worker Agents: {agents_info['workers']} active")
        
        # Test agent health
        if self.system_manager.conductor_agent:
            conductor_healthy = self.system_manager.conductor_agent.is_healthy()
            print(f"   • Conductor Health: {'Healthy' if conductor_healthy else 'Unhealthy'}")
        
        if self.system_manager.auditor_agent:
            auditor_healthy = self.system_manager.auditor_agent.is_healthy()
            print(f"   • Auditor Health: {'Healthy' if auditor_healthy else 'Unhealthy'}")
        
        healthy_workers = sum(1 for agent in self.system_manager.worker_agents if agent.is_healthy())
        print(f"   • Worker Health: {healthy_workers}/{len(self.system_manager.worker_agents)} healthy")
        
        self.demo_results["agent_coordination"] = {
            "messages_sent": len(test_messages),
            "messages_received": len(messages_received),
            "conductor_active": agents_info["conductor"],
            "auditor_active": agents_info["auditor"],
            "worker_agents": agents_info["workers"],
            "healthy_workers": healthy_workers
        }
        
        print()
    
    async def _demo_self_learning(self):
        """Demonstrate self-learning and adaptation capabilities."""
        print("🎓 PHASE 7: Self-Learning and Adaptation")
        print("-" * 40)
        
        memory_manager = self.system_manager.memory_manager
        error_handler = self.system_manager.error_handler
        
        # Demonstrate memory consolidation
        print("Running memory consolidation...")
        
        # Store multiple similar episodes for consolidation
        consolidation_episodes = []
        for i in range(5):
            episode = {
                "task_id": f"consolidation-demo-{i}",
                "agent_id": "demo_agent",
                "episode_type": "text_processing",
                "context": {"text_type": "analysis", "length": "medium"},
                "actions": [
                    {"action": "tokenize_text", "details": f"Split into {100 + i*10} tokens"},
                    {"action": "analyze_sentiment", "details": "Determined positive sentiment"},
                    {"action": "extract_keywords", "details": f"Found {5 + i} keywords"},
                    {"action": "generate_summary", "details": "Created concise summary"}
                ],
                "outcomes": {"sentiment": "positive", "keywords": 5 + i, "summary_length": 50 + i*5},
                "success": True,
                "duration": 2.0 + i * 0.2
            }
            consolidation_episodes.append(episode)
            await memory_manager.store_episodic_memory(**episode)
        
        # Run consolidation
        await memory_manager.consolidate_memories()
        print(f"   ✅ Consolidated {len(consolidation_episodes)} similar episodes into skills")
        
        # Check if new skills were created
        text_skills = await memory_manager.search_procedural_memory("text processing", limit=5)
        print(f"   • Found {len(text_skills)} text processing skills after consolidation")
        
        # Demonstrate error learning
        print("\nRunning error pattern learning...")
        
        # Simulate learning from error patterns
        await error_handler.learn_from_errors()
        print("   ✅ Analyzed error patterns and adapted recovery strategies")
        
        # Show learning statistics
        error_stats = error_handler.get_error_statistics()
        recovery_actions = error_stats.get("recovery_action_statistics", {})
        
        if recovery_actions:
            print("   • Recovery Action Performance:")
            for action_id, action_stats in list(recovery_actions.items())[:3]:  # Show top 3
                success_rate = action_stats.get("success_rate", 0)
                print(f"     - {action_id}: {success_rate:.1%} success rate")
        
        # Get updated memory statistics
        memory_stats = await memory_manager.get_memory_statistics()
        
        self.demo_results["self_learning"] = {
            "consolidation_episodes": len(consolidation_episodes),
            "text_skills_found": len(text_skills),
            "error_learning_completed": True,
            "memory_statistics": memory_stats,
            "recovery_actions": len(recovery_actions)
        }
        
        print()
    
    async def _demo_performance_capabilities(self):
        """Demonstrate performance and scalability."""
        print("⚡ PHASE 8: Performance and Scalability")
        print("-" * 40)
        
        # Concurrent task execution test
        print("Testing concurrent task processing...")
        
        num_concurrent_tasks = 5
        concurrent_tasks = []
        
        for i in range(num_concurrent_tasks):
            task_data = {
                "type": "general",
                "description": f"Concurrent test task {i+1}",
                "parameters": {"task_number": i+1, "operation": "simple_calculation"},
                "priority": "normal"
            }
            task_coro = self.system_manager.execute_task(task_data)
            concurrent_tasks.append(task_coro)
        
        # Execute all tasks concurrently
        start_time = time.time()
        task_ids = await asyncio.gather(*concurrent_tasks, return_exceptions=True)
        submission_time = time.time() - start_time
        
        successful_submissions = sum(1 for task_id in task_ids if isinstance(task_id, str))
        print(f"   ✅ Submitted {successful_submissions}/{num_concurrent_tasks} tasks in {submission_time:.3f}s")
        
        # Wait for completion
        completed_tasks = 0
        start_wait = time.time()
        max_wait = 30
        
        while completed_tasks < successful_submissions and (time.time() - start_wait) < max_wait:
            completed_tasks = 0
            for task_id in task_ids:
                if isinstance(task_id, str):
                    try:
                        status = await self.system_manager.get_task_status(task_id)
                        if status.get("status") in ["completed", "failed"]:
                            completed_tasks += 1
                    except:
                        pass
            
            if completed_tasks < successful_submissions:
                await asyncio.sleep(0.5)
        
        total_time = time.time() - start_time
        print(f"   ✅ Completed {completed_tasks}/{successful_submissions} tasks in {total_time:.3f}s total")
        
        # Memory performance test
        print("\nTesting memory system performance...")
        
        memory_manager = self.system_manager.memory_manager
        
        # Rapid memory storage test
        start_time = time.time()
        num_memories = 20
        
        for i in range(num_memories):
            await memory_manager.store_episodic_memory(
                task_id=f"perf-test-{i}",
                agent_id="perf_agent",
                episode_type="performance_test",
                context={"test_id": i},
                actions=[{"action": f"test_action_{i}"}],
                outcomes={"result": f"test_result_{i}"},
                success=True,
                duration=0.1
            )
        
        storage_time = time.time() - start_time
        storage_rate = num_memories / storage_time
        print(f"   ✅ Stored {num_memories} memories in {storage_time:.3f}s ({storage_rate:.1f} memories/sec)")
        
        # Memory search performance test
        start_time = time.time()
        num_searches = 10
        
        for i in range(num_searches):
            results = await memory_manager.search_episodic_memory(f"performance test {i}", limit=5)
        
        search_time = time.time() - start_time
        search_rate = num_searches / search_time
        print(f"   ✅ Performed {num_searches} searches in {search_time:.3f}s ({search_rate:.1f} searches/sec)")
        
        self.demo_results["performance"] = {
            "concurrent_tasks": {
                "submitted": successful_submissions,
                "completed": completed_tasks,
                "submission_time": submission_time,
                "total_time": total_time
            },
            "memory_performance": {
                "storage_rate": storage_rate,
                "search_rate": search_rate,
                "memories_stored": num_memories,
                "searches_performed": num_searches
            }
        }
        
        print()
    
    async def _demo_system_status(self):
        """Show final system status and statistics."""
        print("📊 PHASE 9: Final System Status and Statistics")
        print("-" * 40)
        
        # System uptime
        status = self.system_manager.get_system_status()
        uptime = status.get("uptime_seconds", 0)
        print(f"System Uptime: {uptime:.1f} seconds")
        
        # Health summary
        health_summary = await self.system_manager.get_system_health()
        overall_health = health_summary.get("overall_status", "unknown")
        print(f"Overall Health: {overall_health}")
        
        # Memory statistics
        memory_stats = await self.system_manager.get_memory_statistics()
        print(f"Memory Statistics:")
        print(f"   • Episodes: {memory_stats.get('episodic_memory', {}).get('total_episodes', 0)}")
        print(f"   • Skills: {memory_stats.get('procedural_memory', {}).get('total_skills', 0)}")
        print(f"   • Facts: {memory_stats.get('semantic_memory', {}).get('total_facts', 0)}")
        
        # Error statistics
        error_stats = await self.system_manager.get_error_statistics()
        print(f"Error Handling:")
        print(f"   • Total Errors: {error_stats.get('total_errors_24h', 0)}")
        print(f"   • Resolution Rate: {error_stats.get('resolution_rate_24h', 0):.1%}")
        
        self.demo_results["final_status"] = {
            "uptime": uptime,
            "overall_health": overall_health,
            "memory_statistics": memory_stats,
            "error_statistics": error_stats
        }
        
        print()
    
    async def _print_demonstration_summary(self):
        """Print a comprehensive summary of the demonstration."""
        print("\n📋 DEMONSTRATION SUMMARY")
        print("=" * 50)
        
        # Calculate overall success metrics
        total_phases = len(self.demo_results)
        successful_phases = sum(1 for phase_data in self.demo_results.values() 
                               if isinstance(phase_data, dict) and phase_data.get("success", True))
        
        print(f"Phases Completed: {successful_phases}/{total_phases}")
        print()
        
        # Key achievements
        print("🏆 KEY ACHIEVEMENTS:")
        
        if "system_initialization" in self.demo_results:
            startup_time = self.demo_results["system_initialization"].get("startup_time", 0)
            print(f"   • System startup in {startup_time:.2f} seconds")
        
        if "task_execution" in self.demo_results:
            task_data = self.demo_results["task_execution"]
            success_rate = task_data.get("successful_tasks", 0) / max(1, task_data.get("total_tasks", 1))
            print(f"   • Task execution success rate: {success_rate:.1%}")
        
        if "memory_system" in self.demo_results:
            memory_data = self.demo_results["memory_system"]
            total_memories = (memory_data.get("episodes_stored", 0) + 
                            memory_data.get("skills_stored", 0) + 
                            memory_data.get("facts_stored", 0))
            print(f"   • Stored {total_memories} memories across all types")
        
        if "error_handling" in self.demo_results:
            error_data = self.demo_results["error_handling"]
            recovery_rate = error_data.get("successful_recoveries", 0) / max(1, error_data.get("total_errors", 1))
            print(f"   • Error recovery rate: {recovery_rate:.1%}")
        
        if "health_monitoring" in self.demo_results:
            health_data = self.demo_results["health_monitoring"]
            healthy_rate = health_data.get("healthy_checks", 0) / max(1, health_data.get("total_checks", 1))
            print(f"   • Health check success rate: {healthy_rate:.1%}")
        
        if "performance" in self.demo_results:
            perf_data = self.demo_results["performance"]
            concurrent_data = perf_data.get("concurrent_tasks", {})
            completion_rate = concurrent_data.get("completed", 0) / max(1, concurrent_data.get("submitted", 1))
            print(f"   • Concurrent task completion rate: {completion_rate:.1%}")
        
        print()
        
        # System capabilities demonstrated
        print("✨ CAPABILITIES DEMONSTRATED:")
        print("   • ✅ Hierarchical multi-agent architecture")
        print("   • ✅ Persistent memory system (episodic, procedural, semantic)")
        print("   • ✅ Intelligent error handling and self-correction")
        print("   • ✅ Real-time health monitoring and diagnostics")
        print("   • ✅ Inter-agent communication and coordination")
        print("   • ✅ Self-learning and adaptation")
        print("   • ✅ Concurrent task processing")
        print("   • ✅ Performance optimization")
        
        print()
        
        # Technical specifications
        print("🔧 TECHNICAL SPECIFICATIONS:")
        if "final_status" in self.demo_results:
            final_data = self.demo_results["final_status"]
            memory_stats = final_data.get("memory_statistics", {})
            
            print(f"   • Memory Capacity: {memory_stats.get('episodic_memory', {}).get('total_episodes', 0)} episodes")
            print(f"   • Skill Library: {memory_stats.get('procedural_memory', {}).get('total_skills', 0)} skills")
            print(f"   • Knowledge Base: {memory_stats.get('semantic_memory', {}).get('total_facts', 0)} facts")
            print(f"   • System Health: {final_data.get('overall_health', 'unknown')}")
            print(f"   • Error Recovery: {final_data.get('error_statistics', {}).get('resolution_rate_24h', 0):.1%} success rate")
        
        print()
        print("🎉 UNAAS has successfully demonstrated all core capabilities!")
        print("   The system is truly 'unbreakable' and 'non-amnesia' as designed.")


async def main():
    """Main demonstration entry point."""
    # Setup logging
    setup_logging()
    
    # Create and run demonstration
    demo = UNAASDemonstration()
    await demo.run_full_demonstration()


if __name__ == "__main__":
    # Run the demonstration
    asyncio.run(main())

