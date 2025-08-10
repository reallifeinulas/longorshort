#!/usr/bin/env python3
"""
LongOrShort Trading API Launcher
Quick start script for development
"""

import os
import sys
import subprocess
import time
from pathlib import Path

def check_dependencies():
    """Check if required packages are installed"""
    required_packages = [
        'fastapi', 'uvicorn', 'asyncpg', 'redis', 
        'ccxt', 'pandas', 'numpy'
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing.append(package)
    
    if missing:
        print(f"❌ Missing packages: {', '.join(missing)}")
        print("Install with: pip install -r requirements.txt")
        return False
    
    print("✅ All required packages are installed")
    return True

def setup_environment():
    """Setup environment variables"""
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️  .env file not found, creating from example...")
        example_file = Path(".env.example")
        if example_file.exists():
            import shutil
            shutil.copy(example_file, env_file)
            print("✅ Created .env file from .env.example")
            print("🔧 Please edit .env file with your configuration")
        else:
            print("❌ .env.example not found")
            return False
    
    return True

def create_directories():
    """Create required directories"""
    directories = ["logs", "data/temp", "monitoring"]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print("✅ Required directories created")

def start_development_server():
    """Start the development server"""
    print("🚀 Starting LongOrShort Trading API...")
    print("📊 Access the API at: http://localhost:8000")
    print("📖 API Documentation: http://localhost:8000/docs")
    print("🩺 Health Check: http://localhost:8000/api/v1/health")
    print("=" * 60)
    
    try:
        # Start uvicorn server
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "app.main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--reload",
            "--log-level", "info"
        ])
    except KeyboardInterrupt:
        print("\n🛑 Server stopped")

def main():
    """Main launcher function"""
    print("🔧 LongOrShort Trading API Setup")
    print("=" * 40)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Setup environment
    if not setup_environment():
        sys.exit(1)
    
    # Create directories
    create_directories()
    
    # Start server
    start_development_server()

if __name__ == "__main__":
    main()
