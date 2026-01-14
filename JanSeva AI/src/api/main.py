"""
FastAPI Application
REST API for backstory consistency verification
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional
import yaml
from loguru import logger
import os
from datetime import datetime

import sys
from pathlib import Path
try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
env_path = PROJECT_ROOT / ".env"
if load_dotenv:
    load_dotenv(env_path)

if __package__ in (None, ""):
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    from src.reasoning.reasoning_pipeline import ReasoningPipeline
    from src.pathway_pipeline.document_ingestion import NovelIngestionPipeline
    from src.database.mongodb_client import MongoDBClient
else:
    from ..reasoning.reasoning_pipeline import ReasoningPipeline
    from ..pathway_pipeline.document_ingestion import NovelIngestionPipeline
    from ..database.mongodb_client import MongoDBClient


# Load configuration
def load_config():
    config_path = "config/config.yaml"
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    return {}


config = load_config()

# Initialize FastAPI app
app = FastAPI(
    title="JanSeva AI - Backstory Consistency Verifier",
    description="API for verifying character backstory consistency with novel narratives",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
reasoning_pipeline = None
ingestion_pipeline = None
db_client = None


@app.on_event("startup")
async def startup_event():
    """Initialize components on startup"""
    global reasoning_pipeline, ingestion_pipeline, db_client
    
    logger.info("Starting API server...")
    
    try:
        reasoning_pipeline = ReasoningPipeline(config)
        ingestion_pipeline = NovelIngestionPipeline(config)
        db_client = MongoDBClient()
        
        logger.info("API server initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize components: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global db_client
    
    if db_client:
        db_client.close()
    
    logger.info("API server shut down")


# Request/Response Models

class BackstoryContent(BaseModel):
    """Backstory content model"""
    character_name: str
    early_life: Optional[str] = None
    formative_experiences: Optional[str] = None
    beliefs: Optional[List[str]] = Field(default_factory=list)
    fears: Optional[List[str]] = Field(default_factory=list)
    ambitions: Optional[List[str]] = Field(default_factory=list)
    assumptions: Optional[List[str]] = Field(default_factory=list)
    relationships: Optional[Dict[str, str]] = Field(default_factory=dict)
    timeline: Optional[List[Dict]] = Field(default_factory=list)


class VerificationRequest(BaseModel):
    """Request model for backstory verification"""
    novel_id: str = Field(..., description="ID of the novel to verify against")
    backstory: BackstoryContent = Field(..., description="Character backstory to verify")
    backstory_id: Optional[str] = Field(None, description="Optional backstory ID")


class VerificationResponse(BaseModel):
    """Response model for verification results"""
    novel_id: str
    backstory_id: str
    label: int = Field(..., description="0 = Contradict, 1 = Consistent")
    confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str
    total_claims: int
    consistent_claims: int
    contradicted_claims: int
    critical_contradictions: List[str]
    evidence_dossier_id: Optional[str] = None
    created_at: datetime


class NovelIngestionRequest(BaseModel):
    """Request model for novel ingestion"""
    novel_id: str
    novel_path: str
    metadata: Optional[Dict] = Field(default_factory=dict)


class NovelIngestionResponse(BaseModel):
    """Response model for ingestion results"""
    novel_id: str
    status: str
    chunks_created: int
    message: str


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime
    database_connected: bool


# API Endpoints

@app.get("/", response_model=Dict)
async def root():
    """Root endpoint"""
    return {
        "name": "JanSeva AI - Backstory Consistency Verifier",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "/health": "Health check",
            "/verify": "Verify backstory consistency (POST)",
            "/ingest": "Ingest a novel (POST)",
            "/novels": "List novels (GET)",
            "/analysis/{novel_id}/{backstory_id}": "Get analysis result (GET)",
            "/evidence/{novel_id}/{backstory_id}": "Get evidence dossier (GET)"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    db_connected = False
    
    try:
        if db_client:
            stats = db_client.get_stats()
            db_connected = True
    except:
        pass
    
    return {
        "status": "healthy" if db_connected else "degraded",
        "timestamp": datetime.utcnow(),
        "database_connected": db_connected
    }


@app.post("/verify", response_model=VerificationResponse)
async def verify_backstory(request: VerificationRequest):
    """
    Verify if a backstory is consistent with a novel.
    
    This is the main endpoint for the consistency verification task.
    """
    logger.info(f"Verification request for novel: {request.novel_id}")
    
    try:
        # Check if novel exists
        novel = db_client.get_novel(request.novel_id)
        if not novel:
            raise HTTPException(
                status_code=404,
                detail=f"Novel not found: {request.novel_id}"
            )
        
        # Run verification pipeline
        result = reasoning_pipeline.verify_backstory(
            novel_id=request.novel_id,
            backstory=request.backstory.dict(),
            backstory_id=request.backstory_id
        )
        
        return VerificationResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Verification error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ingest", response_model=NovelIngestionResponse)
async def ingest_novel(request: NovelIngestionRequest, background_tasks: BackgroundTasks):
    """
    Ingest a novel for processing.
    
    This processes the novel and stores it in the database with embeddings.
    """
    logger.info(f"Ingestion request for novel: {request.novel_id}")
    
    try:
        # Check if file exists
        if not os.path.exists(request.novel_path):
            raise HTTPException(
                status_code=400,
                detail=f"Novel file not found: {request.novel_path}"
            )
        
        # Start ingestion (can be done in background for large novels)
        result = ingestion_pipeline.ingest_novel(
            novel_path=request.novel_path,
            novel_id=request.novel_id,
            metadata=request.metadata
        )
        
        return NovelIngestionResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/novels", response_model=List[Dict])
async def list_novels(limit: int = 100):
    """List all ingested novels"""
    try:
        novels = db_client.list_novels(limit=limit)
        
        # Remove full text for listing
        for novel in novels:
            if "text" in novel:
                del novel["text"]
            # Convert ObjectId to string
            if "_id" in novel:
                novel["_id"] = str(novel["_id"])
        
        return novels
        
    except Exception as e:
        logger.error(f"Error listing novels: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/analysis/{novel_id}/{backstory_id}", response_model=VerificationResponse)
async def get_analysis(novel_id: str, backstory_id: str):
    """Get a previously computed analysis result"""
    try:
        analysis = db_client.get_analysis(novel_id, backstory_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis not found for novel={novel_id}, backstory={backstory_id}"
            )
        
        # Convert ObjectId to string
        if "_id" in analysis:
            analysis["_id"] = str(analysis["_id"])
        
        return VerificationResponse(**analysis)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/evidence/{novel_id}/{backstory_id}", response_model=Dict)
async def get_evidence_dossier(novel_id: str, backstory_id: str):
    """Get the evidence dossier for an analysis"""
    try:
        dossier = db_client.get_evidence_dossier(novel_id, backstory_id)
        
        if not dossier:
            raise HTTPException(
                status_code=404,
                detail=f"Evidence dossier not found for novel={novel_id}, backstory={backstory_id}"
            )
        
        # Convert ObjectId to string
        if "_id" in dossier:
            dossier["_id"] = str(dossier["_id"])
        
        return dossier
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving dossier: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats", response_model=Dict)
async def get_stats():
    """Get database statistics"""
    try:
        stats = db_client.get_stats()
        return {
            "database_stats": stats,
            "timestamp": datetime.utcnow()
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    
    uvicorn.run(app, host=host, port=port)

# main.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from src.api.main import app  # uvicorn looks for this symbol
