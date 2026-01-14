"""
Database Schema Definitions
Defines the structure of documents stored in MongoDB
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field


# Novel Schema

class NovelMetadata(BaseModel):
    """Metadata for a novel"""
    title: Optional[str] = None
    author: Optional[str] = None
    genre: Optional[str] = None
    publication_year: Optional[int] = None
    word_count: Optional[int] = None
    source: Optional[str] = None


class NovelDocument(BaseModel):
    """Schema for novel documents"""
    novel_id: str = Field(..., description="Unique identifier for the novel")
    text: str = Field(..., description="Full text of the novel")
    metadata: NovelMetadata = Field(default_factory=NovelMetadata)
    status: str = Field(default="pending", description="Processing status")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# Chunk Schema

class ChunkMetadata(BaseModel):
    """Metadata for a text chunk"""
    start_sentence: Optional[int] = None
    end_sentence: Optional[int] = None
    char_count: int = 0
    word_count: int = 0
    sentence_count: int = 0
    chapter: Optional[str] = None
    chapter_index: Optional[int] = None
    potential_entities: List[str] = Field(default_factory=list)
    has_dialogue: bool = False
    dialogue_count: int = 0


class ChunkDocument(BaseModel):
    """Schema for chunk documents"""
    chunk_id: str = Field(..., description="Unique identifier for the chunk")
    novel_id: str = Field(..., description="ID of the parent novel")
    chunk_index: int = Field(..., description="Sequential index of this chunk")
    text: str = Field(..., description="Text content of the chunk")
    embedding: List[float] = Field(default_factory=list, description="Vector embedding")
    metadata: ChunkMetadata = Field(default_factory=ChunkMetadata)
    created_at: datetime = Field(default_factory=datetime.utcnow)


# Backstory Schema

class BackstoryContent(BaseModel):
    """Content of a character backstory"""
    character_name: str = Field(..., description="Name of the character")
    early_life: Optional[str] = None
    formative_experiences: Optional[str] = None
    beliefs: Optional[List[str]] = Field(default_factory=list)
    fears: Optional[List[str]] = Field(default_factory=list)
    ambitions: Optional[List[str]] = Field(default_factory=list)
    assumptions: Optional[List[str]] = Field(default_factory=list)
    relationships: Optional[Dict[str, str]] = Field(default_factory=dict)
    timeline: Optional[List[Dict[str, Any]]] = Field(default_factory=list)


class BackstoryDocument(BaseModel):
    """Schema for backstory documents"""
    backstory_id: str = Field(..., description="Unique identifier for the backstory")
    novel_id: str = Field(..., description="ID of the associated novel")
    content: BackstoryContent = Field(..., description="Backstory content")
    created_at: datetime = Field(default_factory=datetime.utcnow)


# Claim Schema

class Claim(BaseModel):
    """A single atomic claim from a backstory"""
    claim_id: str = Field(..., description="Unique identifier for the claim")
    text: str = Field(..., description="Text of the claim")
    category: str = Field(..., description="Category of claim")
    verifiable: bool = Field(default=True)
    importance: str = Field(default="medium", description="Importance level")
    temporal_marker: Optional[str] = None
    dependencies: List[str] = Field(default_factory=list, description="IDs of dependent claims")


# Evidence Schema

class Evidence(BaseModel):
    """Evidence linking excerpts to claims"""
    evidence_id: str = Field(..., description="Unique identifier for the evidence")
    claim_id: str = Field(..., description="ID of the associated claim")
    chunk_id: str = Field(..., description="ID of the source chunk")
    excerpt: str = Field(..., description="Relevant text excerpt")
    evidence_type: str = Field(..., description="Type of evidence")
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    reasoning: str = Field(..., description="Explanation of relevance")
    key_phrases: List[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)


class EvidenceDossier(BaseModel):
    """Complete evidence dossier for a backstory"""
    novel_id: str
    backstory_id: str
    claims: List[Claim]
    evidence_items: List[Evidence]
    claim_evidence_map: Dict[str, List[str]]  # claim_id -> evidence_ids
    created_at: datetime = Field(default_factory=datetime.utcnow)


# Analysis Result Schema

class ClaimAnalysis(BaseModel):
    """Analysis result for a single claim"""
    claim_id: str
    claim_text: str
    is_consistent: bool
    confidence: float = Field(..., ge=0.0, le=1.0)
    supporting_evidence_count: int = 0
    contradicting_evidence_count: int = 0
    reasoning: str
    key_evidence_for: List[str] = Field(default_factory=list)
    key_evidence_against: List[str] = Field(default_factory=list)


class ConsistencyAnalysis(BaseModel):
    """Complete consistency analysis result"""
    novel_id: str
    backstory_id: str
    label: int = Field(..., ge=0, le=1, description="0=Contradict, 1=Consistent")
    confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str = Field(..., description="Comprehensive explanation")
    
    # Summary statistics
    total_claims: int
    consistent_claims: int
    contradicted_claims: int
    ambiguous_claims: int
    
    # Detailed results
    claim_analyses: List[ClaimAnalysis]
    critical_contradictions: List[str] = Field(default_factory=list)
    strong_support: List[str] = Field(default_factory=list)
    
    # Evidence dossier reference
    evidence_dossier_id: Optional[str] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow)


# Character State Tracking

class CharacterState(BaseModel):
    """State of a character at a point in time"""
    character_name: str
    timestamp: str = Field(..., description="Chapter or time marker")
    location: Optional[str] = None
    emotional_state: Optional[str] = None
    beliefs: List[str] = Field(default_factory=list)
    relationships: Dict[str, str] = Field(default_factory=dict)
    goals: List[str] = Field(default_factory=list)
    changes_from_previous: List[str] = Field(default_factory=list)


class CharacterTimeline(BaseModel):
    """Timeline of character states throughout narrative"""
    character_name: str
    novel_id: str
    states: List[CharacterState] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
