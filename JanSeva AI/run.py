"""
Main Execution Script
Runs the JanSeva AI system
"""

import os
import sys
from pathlib import Path
import yaml
from loguru import logger

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        """Basic fallback .env loader if python-dotenv is unavailable."""
        path = dotenv_path or ".env"
        logger.warning("python-dotenv not installed; using built-in fallback loader")
        if not os.path.exists(path):
            logger.warning(f"Fallback loader could not find .env file at: {path}")
            return False
        with open(path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.api.main import app
from src.pathway_pipeline.document_ingestion import NovelIngestionPipeline
from src.reasoning.reasoning_pipeline import ReasoningPipeline
from src.database.mongodb_client import MongoDBClient


def setup_logging():
    """Configure logging"""
    log_config = {
        "handlers": [
            {
                "sink": sys.stdout,
                "format": "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
                "level": "INFO"
            },
            {
                "sink": "logs/app.log",
                "format": "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
                "level": "INFO",
                "rotation": "500 MB",
                "retention": "10 days"
            },
            {
                "sink": "logs/error.log",
                "format": "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
                "level": "ERROR",
                "rotation": "500 MB",
                "retention": "10 days"
            }
        ]
    }
    
    # Create logs directory
    os.makedirs("logs", exist_ok=True)
    
    # Configure logger
    logger.remove()  # Remove default handler
    for handler in log_config["handlers"]:
        logger.add(**handler)
    
    logger.info("Logging configured")


def load_configuration():
    """Load configuration from files"""
    # Load environment variables
    env_file = ".env"
    if os.path.exists(env_file):
        load_dotenv(env_file)
        logger.info(f"Loaded environment from {env_file}")
    else:
        logger.warning(f".env file not found, using system environment")
    
    # Load config.yaml
    config_file = "config/config.yaml"
    if os.path.exists(config_file):
        with open(config_file, 'r') as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded configuration from {config_file}")
        return config
    else:
        logger.warning(f"Config file not found: {config_file}")
        return {}


def check_dependencies():
    """Check if all dependencies are available"""
    logger.info("Checking dependencies...")
    
    issues = []
    
    # Check OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        issues.append("OPENAI_API_KEY not set in environment")
    
    # Check MongoDB connection
    try:
        client = MongoDBClient()
        stats = client.get_stats()
        logger.info(f"MongoDB connected: {stats}")
        client.close()
    except Exception as e:
        issues.append(f"MongoDB connection failed: {e}")
    
    # Check required directories
    required_dirs = ["data", "logs", "config"]
    for dir_name in required_dirs:
        if not os.path.exists(dir_name):
            os.makedirs(dir_name, exist_ok=True)
            logger.info(f"Created directory: {dir_name}")
    
    if issues:
        logger.error("Dependency check failed:")
        for issue in issues:
            logger.error(f"  - {issue}")
        return False
    
    logger.info("All dependencies OK")
    return True


def run_api_server():
    """Run the FastAPI server"""
    import uvicorn
    
    logger.info("Starting API server...")
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    workers = int(os.getenv("API_WORKERS", 1))
    
    uvicorn.run(
        "src.api.main:app",
        host=host,
        port=port,
        workers=workers,
        reload=False,
        log_level="info"
    )


def run_example():
    """Run an example verification"""
    logger.info("Running example verification...")
    
    config = load_configuration()
    
    # Example backstory
    backstory = {
        "character_name": "John Smith",
        "early_life": "John grew up in a wealthy family in New York City during the 1990s.",
        "formative_experiences": "He lost his parents in a car accident when he was 15.",
        "beliefs": ["Family is the most important thing", "Money can't buy happiness"],
        "fears": ["Being alone", "Losing loved ones"],
        "ambitions": ["Build a successful company", "Help others"],
        "assumptions": ["The world is fundamentally good", "Hard work pays off"]
    }
    
    # This would require an actual novel to be ingested first
    logger.info("Example backstory:")
    logger.info(yaml.dump(backstory, default_flow_style=False))
    
    logger.info("To verify this backstory, first ingest a novel using the API:")
    logger.info("  POST /ingest with novel file path")
    logger.info("Then verify using:")
    logger.info("  POST /verify with novel_id and backstory")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="JanSeva AI - Backstory Consistency Verifier")
    parser.add_argument(
        "command",
        choices=["api", "example", "check"],
        help="Command to run: api (start server), example (run example), check (check dependencies)"
    )
    
    args = parser.parse_args()
    
    # Setup
    setup_logging()
    logger.info("=" * 60)
    logger.info("JanSeva AI - Backstory Consistency Verifier")
    logger.info("Track A: Systems Reasoning with NLP and Generative AI")
    logger.info("=" * 60)
    
    config = load_configuration()
    
    # Run command
    if args.command == "check":
        success = check_dependencies()
        sys.exit(0 if success else 1)
    
    elif args.command == "example":
        if not check_dependencies():
            logger.error("Please fix dependency issues first")
            sys.exit(1)
        run_example()
    
    elif args.command == "api":
        if not check_dependencies():
            logger.error("Please fix dependency issues first")
            sys.exit(1)
        run_api_server()


if __name__ == "__main__":
    main()
