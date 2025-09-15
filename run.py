#!/usr/bin/env python3
"""
Run script for the Exam Platform API

This script properly sets up the Python path and runs the FastAPI application.
Usage: python run.py
"""

import sys
import os
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

if __name__ == "__main__":
    import uvicorn
    
    print("Starting Exam Platform API...")
    print(f"Project root: {project_root}")
    
    uvicorn.run(
        "app.main:app",  # Use import string for proper reload functionality
        host="0.0.0.0",
        port=8000,
        reload=True,  # Enable auto-reload for development
        access_log=True
    )