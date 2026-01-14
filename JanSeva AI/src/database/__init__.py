"""Database package initialization"""

from .mongodb_client import MongoDBClient
from .schema import (
    NovelDocument,
    ChunkDocument,
    BackstoryDocument,
    EvidenceDossier,
    ConsistencyAnalysis,
    Claim,
    Evidence
)

__all__ = [
    "MongoDBClient",
    "NovelDocument",
    "ChunkDocument",
    "BackstoryDocument",
    "EvidenceDossier",
    "ConsistencyAnalysis",
    "Claim",
    "Evidence"
]
