#!/usr/bin/env python3
"""
UNAAS Setup Script

This script initializes the UNAAS system, including:
- Database initialization
- Directory creation
- Configuration setup
- Health checks
"""

import asyncio
import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from unaas.core.database import init_database
from unaas.core.config import get_settings
from unaas.utils.system_manager import create_system_manager


async def setup_unaas():
    """Initialize the UNAAS system."""
    print("🚀 Initializing UNAAS System...")
    
    # Create necessary directories
    directories = [
        "data/logs",
        "data/cache", 
        "data/memory",
        "config"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"✅ Created directory: {directory}")
    
    # Initialize database
    print("🗄️  Initializing database...")
    try:
        await init_database()
        print("✅ Database initialized successfully")
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False
    
    # Test system startup
    print("🧪 Testing system startup...")
    try:
        system = create_system_manager()
        await system.start()
        
        # Get system health
        health = await system.get_system_health()
        print(f"✅ System health: {health['status']}")
        
        await system.stop()
        print("✅ System test completed successfully")
        
    except Exception as e:
        print(f"❌ System test failed: {e}")
        return False
    
    print("🎉 UNAAS setup completed successfully!")
    return True


def main():
    """Main setup function."""
    print("=" * 50)
    print("UNAAS Setup Script")
    print("=" * 50)
    
    # Check Python version
    if sys.version_info < (3, 11):
        print("❌ Python 3.11+ is required")
        sys.exit(1)
    
    # Run setup
    success = asyncio.run(setup_unaas())
    
    if success:
        print("\n🎯 Next steps:")
        print("1. Copy env.example to .env and configure your settings")
        print("2. Set your API keys in the .env file")
        print("3. Run: python demo.py")
        print("4. Or start the API server: python -m uvicorn src.unaas.api.main:app")
    else:
        print("\n❌ Setup failed. Please check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
