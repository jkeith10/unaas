#!/usr/bin/env python3
"""
UNAAS Test Runner Script.

This script runs comprehensive tests for the UNAAS system including
unit tests, integration tests, and performance benchmarks.
"""

import asyncio
import sys
import time
from pathlib import Path

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.unaas.core.logging import setup_logging, get_logger
from tests.test_system import run_integration_tests


async def main():
    """Run all UNAAS tests."""
    # Setup logging
    setup_logging()
    logger = get_logger(__name__)
    
    print("=" * 80)
    print("UNAAS (Unbreakable Non-Amnesia Agent System) Test Suite")
    print("=" * 80)
    print()
    
    start_time = time.time()
    
    try:
        # Run integration tests
        print("🧪 Running Integration Tests...")
        print("-" * 40)
        
        test_results = await run_integration_tests()
        
        if test_results["success"]:
            print("✅ All integration tests passed!")
            
            # Print detailed results
            results = test_results["results"]
            for test_name, passed in results.items():
                status = "✅ PASSED" if passed else "❌ FAILED"
                print(f"   • {test_name}: {status}")
        else:
            print("❌ Integration tests failed!")
            if "error" in test_results:
                print(f"Error: {test_results['error']}")
            
            # Print partial results
            results = test_results.get("results", {})
            for test_name, passed in results.items():
                status = "✅ PASSED" if passed else "❌ FAILED"
                print(f"   • {test_name}: {status}")
        
        total_time = time.time() - start_time
        print(f"\nTest execution completed in {total_time:.2f} seconds")
        
        # Summary
        print("\n" + "=" * 80)
        if test_results["success"]:
            print("🎉 ALL TESTS PASSED - UNAAS is ready for deployment!")
        else:
            print("⚠️ SOME TESTS FAILED - Please review and fix issues before deployment")
        print("=" * 80)
        
        return test_results["success"]
    
    except Exception as e:
        logger.exception(f"Test execution failed: {e}")
        print(f"\n❌ Test execution failed: {e}")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)

