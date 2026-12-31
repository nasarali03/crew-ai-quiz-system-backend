#!/usr/bin/env python3
"""
Run script for the Quiz System Backend
"""

import uvicorn

from app.config.settings import ENVIRONMENT, HOST, PORT, RELOAD

if __name__ == "__main__":
    print(f"Starting Quiz System Backend...")
    print(f"Host: {HOST}")
    print(f"Port: {PORT}")
    print(f"Reload: {RELOAD}")
    print(f"Environment: {ENVIRONMENT}")
    
    # Run the application
    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=RELOAD,
        log_level="info"
    )