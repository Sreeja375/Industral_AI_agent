import asyncio
import os
import sys

# Ensure backend package is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import init_db
from loguru import logger

def main():
    logger.info("Initializing SQLite database for IndustrialBrain AI...")
    init_db()
    logger.info("SQLite Database initialized successfully.")
    
if __name__ == "__main__":
    main()
