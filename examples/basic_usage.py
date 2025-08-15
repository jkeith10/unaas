#!/usr/bin/env python3
"""
Basic UNAAS Usage Example

This example demonstrates the basic usage of UNAAS:
- System initialization
- Task execution
- Memory operations
- Error handling
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from unaas.utils.system_manager import create_system_manager


async def basic_example():
    """Basic UNAAS usage example."""
    print("🚀 Starting UNAAS Basic Example...")
    
    # Create system manager
    system = create_system_manager()
    
    try:
        # Start the system
        print("📡 Starting UNAAS system...")
        await system.start()
        print("✅ System started successfully")
        
        # Execute a simple task
        print("\n📝 Executing a simple calculation task...")
        task_id = await system.execute_task({
            "type": "general",
            "description": "Calculate the factorial of 5",
            "parameters": {"number": 5},
            "priority": "normal"
        })
        print(f"✅ Task submitted with ID: {task_id}")
        
        # Wait for task completion
        print("⏳ Waiting for task completion...")
        import time
        for i in range(10):  # Wait up to 10 seconds
            status = await system.get_task_status(task_id)
            print(f"Task status: {status['status']}")
            
            if status['status'] in ['completed', 'failed']:
                break
                
            await asyncio.sleep(1)
        
        # Get system health
        print("\n🏥 Checking system health...")
        health = await system.get_system_health()
        print(f"System health: {health['status']}")
        print(f"Active agents: {health['active_agents']}")
        print(f"Memory usage: {health['memory_usage']}%")
        
        # Get memory statistics
        print("\n🧠 Memory statistics...")
        memory_stats = await system.get_memory_statistics()
        print(f"Episodic memories: {memory_stats['episodic_count']}")
        print(f"Procedural memories: {memory_stats['procedural_count']}")
        print(f"Semantic memories: {memory_stats['semantic_count']}")
        
        # Execute a web task
        print("\n🌐 Executing a web task...")
        web_task_id = await system.execute_task({
            "type": "web",
            "description": "Get the current time from worldtimeapi.org",
            "parameters": {"url": "http://worldtimeapi.org/api/ip"},
            "priority": "normal"
        })
        print(f"✅ Web task submitted with ID: {web_task_id}")
        
        # Wait for web task
        for i in range(15):  # Wait up to 15 seconds for web task
            status = await system.get_task_status(web_task_id)
            if status['status'] in ['completed', 'failed']:
                print(f"Web task completed with status: {status['status']}")
                if status['status'] == 'completed':
                    print(f"Result: {status.get('result', 'No result available')}")
                break
            await asyncio.sleep(1)
        
        print("\n🎉 Basic example completed successfully!")
        
    except Exception as e:
        print(f"❌ Error during execution: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        # Stop the system
        print("\n🛑 Stopping UNAAS system...")
        await system.stop()
        print("✅ System stopped successfully")


async def error_handling_example():
    """Demonstrate error handling capabilities."""
    print("\n🛡️  Error Handling Example...")
    
    system = create_system_manager()
    
    try:
        await system.start()
        
        # Submit a task that will likely fail
        print("📝 Submitting a task that will trigger error handling...")
        task_id = await system.execute_task({
            "type": "web",
            "description": "Access a non-existent URL to test error handling",
            "parameters": {"url": "http://this-domain-does-not-exist-12345.com"},
            "priority": "normal"
        })
        
        # Monitor the task
        for i in range(10):
            status = await system.get_task_status(task_id)
            print(f"Task status: {status['status']}")
            
            if status['status'] in ['completed', 'failed']:
                print(f"Final status: {status['status']}")
                if 'error' in status:
                    print(f"Error details: {status['error']}")
                break
                
            await asyncio.sleep(1)
        
        # Check error statistics
        print("\n📊 Error statistics...")
        error_stats = await system.get_error_statistics()
        print(f"Total errors: {error_stats['total_errors']}")
        print(f"Recovered errors: {error_stats['recovered_errors']}")
        print(f"Recovery rate: {error_stats['recovery_rate']:.2%}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        
    finally:
        await system.stop()


def main():
    """Main function."""
    print("=" * 60)
    print("UNAAS Basic Usage Examples")
    print("=" * 60)
    
    # Run basic example
    asyncio.run(basic_example())
    
    # Run error handling example
    asyncio.run(error_handling_example())
    
    print("\n🎯 Examples completed!")
    print("Check the logs in data/logs/ for detailed information.")


if __name__ == "__main__":
    main()
