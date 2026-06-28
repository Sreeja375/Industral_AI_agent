import os
import sys
from loguru import logger

# Ensure backend package is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.knowledge_graph.neo4j_client import get_neo4j_client

def main():
    logger.info("Initializing Neo4j Graph Schema...")
    client = get_neo4j_client()
    
    if not client.is_available:
        logger.error("Neo4j is not available. Please ensure it is running and credentials are correct.")
        sys.exit(1)
        
    client.setup_schema()
    logger.info("Neo4j Schema initialized successfully.")
    
if __name__ == "__main__":
    main()
