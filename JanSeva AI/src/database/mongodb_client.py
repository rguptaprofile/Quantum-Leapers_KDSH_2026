"""
MongoDB Client for JanSeva AI
Handles all database operations with real-time capabilities
"""

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, OperationFailure
from typing import Dict, List, Optional, Any
import os
from datetime import datetime
from loguru import logger
import numpy as np


class MongoDBClient:
    """
    MongoDB client for storing and retrieving novels, backstories, and analysis results.
    
    Collections:
    - novels: Full novel texts with metadata
    - chunks: Chunked novel segments with embeddings
    - backstories: Character backstory claims
    - analyses: Consistency analysis results
    - evidence_dossiers: Evidence linking for backstories
    """
    
    def __init__(self):
        """Initialize MongoDB connection"""
        # Get MongoDB URI from environment
        mongodb_uri = os.getenv("MONGODB_URI", "mongodb+srv://rahulua2503cdh466_db_user:zMvNsZrQwx68lNhH@cluster0.c1wtnyk.mongodb.net/janseva_ai?retryWrites=true&w=majority")
        db_name = os.getenv("MONGODB_DATABASE", "janseva_ai")
        
        try:
            self.client = MongoClient(mongodb_uri, serverSelectionTimeoutMS=5000)
            # Test connection
            self.client.admin.command('ping')
            
            self.db = self.client[db_name]
            
            # Initialize collections
            self.novels = self.db["novels"]
            self.chunks = self.db["chunks"]
            self.backstories = self.db["backstories"]
            self.analyses = self.db["analyses"]
            self.evidence_dossiers = self.db["evidence_dossiers"]
            
            # Create indexes
            self._create_indexes()
            
            logger.info(f"Connected to MongoDB: {db_name}")
            
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def _create_indexes(self):
        """Creates necessary indexes for efficient querying"""
        # Novels indexes
        self.novels.create_index("novel_id", unique=True)
        self.novels.create_index("status")
        
        # Chunks indexes
        self.chunks.create_index([("novel_id", ASCENDING), ("chunk_index", ASCENDING)])
        self.chunks.create_index("chunk_id", unique=True)
        self.chunks.create_index("novel_id")
        
        # For text search
        self.chunks.create_index([("text", "text")])
        
        # Backstories indexes
        self.backstories.create_index("backstory_id", unique=True)
        self.backstories.create_index("novel_id")
        
        # Analyses indexes
        self.analyses.create_index([("novel_id", ASCENDING), ("backstory_id", ASCENDING)])
        self.analyses.create_index("created_at", expireAfterSeconds=2592000)  # 30 days TTL
        
        logger.info("Created database indexes")
    
    # Novel Operations
    
    def store_novel(self, novel_doc: Dict) -> str:
        """
        Stores a novel in the database.
        
        Args:
            novel_doc: Novel document with text and metadata
            
        Returns:
            Novel ID
        """
        novel_doc["created_at"] = datetime.utcnow()
        novel_doc["updated_at"] = datetime.utcnow()
        
        result = self.novels.update_one(
            {"novel_id": novel_doc["novel_id"]},
            {"$set": novel_doc},
            upsert=True
        )
        
        logger.info(f"Stored novel: {novel_doc['novel_id']}")
        
        return novel_doc["novel_id"]
    
    def get_novel(self, novel_id: str) -> Optional[Dict]:
        """
        Retrieves a novel by ID.
        
        Args:
            novel_id: Novel identifier
            
        Returns:
            Novel document or None
        """
        novel = self.novels.find_one({"novel_id": novel_id})
        return novel
    
    def update_novel_status(self, novel_id: str, status: str):
        """
        Updates the processing status of a novel.
        
        Args:
            novel_id: Novel identifier
            status: New status (processing, completed, failed)
        """
        self.novels.update_one(
            {"novel_id": novel_id},
            {"$set": {"status": status, "updated_at": datetime.utcnow()}}
        )
        
        logger.info(f"Updated novel {novel_id} status to: {status}")
    
    def list_novels(self, limit: int = 100) -> List[Dict]:
        """
        Lists all novels in the database.
        
        Args:
            limit: Maximum number of novels to return
            
        Returns:
            List of novel documents
        """
        novels = list(self.novels.find().limit(limit))
        return novels
    
    # Chunk Operations
    
    def store_chunks(self, chunks: List[Dict]) -> int:
        """
        Batch stores chunks in the database.
        
        Args:
            chunks: List of chunk documents
            
        Returns:
            Number of chunks inserted
        """
        if not chunks:
            return 0
        
        # Add timestamps
        for chunk in chunks:
            chunk["created_at"] = datetime.utcnow()
        
        # Batch insert
        try:
            result = self.chunks.insert_many(chunks, ordered=False)
            count = len(result.inserted_ids)
            logger.info(f"Stored {count} chunks")
            return count
        except Exception as e:
            logger.error(f"Error storing chunks: {e}")
            return 0
    
    def upsert_chunk(self, chunk: Dict):
        """
        Inserts or updates a single chunk.
        
        Args:
            chunk: Chunk document
        """
        chunk["updated_at"] = datetime.utcnow()
        
        self.chunks.update_one(
            {"chunk_id": chunk["chunk_id"]},
            {"$set": chunk},
            upsert=True
        )
    
    def get_chunk(self, chunk_id: str) -> Optional[Dict]:
        """
        Retrieves a chunk by ID.
        
        Args:
            chunk_id: Chunk identifier
            
        Returns:
            Chunk document or None
        """
        chunk = self.chunks.find_one({"chunk_id": chunk_id})
        return chunk
    
    def get_chunks_by_novel(self, novel_id: str) -> List[Dict]:
        """
        Retrieves all chunks for a novel.
        
        Args:
            novel_id: Novel identifier
            
        Returns:
            List of chunk documents
        """
        chunks = list(self.chunks.find({"novel_id": novel_id}).sort("chunk_index", ASCENDING))
        return chunks
    
    def get_chunk_range(
        self, 
        novel_id: str, 
        start_index: int, 
        end_index: int
    ) -> List[Dict]:
        """
        Retrieves a range of chunks by index.
        
        Args:
            novel_id: Novel identifier
            start_index: Starting chunk index
            end_index: Ending chunk index (exclusive)
            
        Returns:
            List of chunk documents
        """
        chunks = list(self.chunks.find({
            "novel_id": novel_id,
            "chunk_index": {"$gte": start_index, "$lt": end_index}
        }).sort("chunk_index", ASCENDING))
        
        return chunks
    
    # Vector Search Operations
    
    def vector_search(
        self,
        novel_id: str,
        query_embedding: List[float],
        top_k: int = 10,
        metadata_filter: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Performs vector similarity search using cosine similarity.
        
        Args:
            novel_id: Novel to search in
            query_embedding: Query vector
            top_k: Number of results to return
            metadata_filter: Optional metadata constraints
            
        Returns:
            List of relevant chunks with similarity scores
        """
        # Build query
        query = {"novel_id": novel_id}
        
        if metadata_filter:
            for key, value in metadata_filter.items():
                query[f"metadata.{key}"] = value
        
        # Get all chunks (in production, use a vector database like Pinecone or Qdrant)
        chunks = list(self.chunks.find(query))
        
        if not chunks:
            return []
        
        # Calculate cosine similarity
        query_vector = np.array(query_embedding)
        query_norm = np.linalg.norm(query_vector)
        
        results = []
        for chunk in chunks:
            if "embedding" not in chunk or not chunk["embedding"]:
                continue
            
            chunk_vector = np.array(chunk["embedding"])
            chunk_norm = np.linalg.norm(chunk_vector)
            
            if chunk_norm == 0 or query_norm == 0:
                similarity = 0.0
            else:
                similarity = np.dot(query_vector, chunk_vector) / (query_norm * chunk_norm)
            
            chunk["similarity_score"] = float(similarity)
            results.append(chunk)
        
        # Sort by similarity
        results.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        return results[:top_k]
    
    def keyword_search(
        self,
        novel_id: str,
        keywords: List[str],
        top_k: int = 10
    ) -> List[Dict]:
        """
        Performs keyword-based text search.
        
        Args:
            novel_id: Novel to search in
            keywords: List of keywords
            top_k: Number of results
            
        Returns:
            List of matching chunks
        """
        # Build text search query
        search_query = " ".join(keywords)
        
        results = list(self.chunks.find(
            {
                "novel_id": novel_id,
                "$text": {"$search": search_query}
            },
            {"score": {"$meta": "textScore"}}
        ).sort([("score", {"$meta": "textScore"})]).limit(top_k))
        
        # Add match score
        for result in results:
            result["match_score"] = result.pop("score", 0.0)
        
        return results
    
    # Backstory Operations
    
    def store_backstory(self, backstory_doc: Dict) -> str:
        """
        Stores a character backstory.
        
        Args:
            backstory_doc: Backstory document
            
        Returns:
            Backstory ID
        """
        backstory_doc["created_at"] = datetime.utcnow()
        
        result = self.backstories.insert_one(backstory_doc)
        
        logger.info(f"Stored backstory: {backstory_doc['backstory_id']}")
        
        return str(result.inserted_id)
    
    def get_backstory(self, backstory_id: str) -> Optional[Dict]:
        """
        Retrieves a backstory by ID.
        
        Args:
            backstory_id: Backstory identifier
            
        Returns:
            Backstory document or None
        """
        backstory = self.backstories.find_one({"backstory_id": backstory_id})
        return backstory
    
    # Analysis Operations
    
    def store_analysis(self, analysis_doc: Dict) -> str:
        """
        Stores a consistency analysis result.
        
        Args:
            analysis_doc: Analysis document
            
        Returns:
            Analysis ID
        """
        analysis_doc["created_at"] = datetime.utcnow()
        
        result = self.analyses.insert_one(analysis_doc)
        
        logger.info(f"Stored analysis for novel: {analysis_doc['novel_id']}")
        
        return str(result.inserted_id)
    
    def get_analysis(
        self, 
        novel_id: str, 
        backstory_id: str
    ) -> Optional[Dict]:
        """
        Retrieves a cached analysis result.
        
        Args:
            novel_id: Novel identifier
            backstory_id: Backstory identifier
            
        Returns:
            Analysis document or None
        """
        analysis = self.analyses.find_one({
            "novel_id": novel_id,
            "backstory_id": backstory_id
        })
        
        return analysis
    
    # Evidence Dossier Operations
    
    def store_evidence_dossier(self, dossier_doc: Dict) -> str:
        """
        Stores an evidence dossier.
        
        Args:
            dossier_doc: Dossier document
            
        Returns:
            Dossier ID
        """
        dossier_doc["created_at"] = datetime.utcnow()
        
        result = self.evidence_dossiers.insert_one(dossier_doc)
        
        logger.info(f"Stored evidence dossier")
        
        return str(result.inserted_id)
    
    def get_evidence_dossier(
        self,
        novel_id: str,
        backstory_id: str
    ) -> Optional[Dict]:
        """
        Retrieves an evidence dossier.
        
        Args:
            novel_id: Novel identifier
            backstory_id: Backstory identifier
            
        Returns:
            Dossier document or None
        """
        dossier = self.evidence_dossiers.find_one({
            "novel_id": novel_id,
            "backstory_id": backstory_id
        })
        
        return dossier
    
    # Utility Methods
    
    def clear_collection(self, collection_name: str):
        """
        Clears all documents from a collection (use with caution).
        
        Args:
            collection_name: Name of collection to clear
        """
        if collection_name in ["novels", "chunks", "backstories", "analyses", "evidence_dossiers"]:
            self.db[collection_name].delete_many({})
            logger.warning(f"Cleared collection: {collection_name}")
    
    def get_stats(self) -> Dict:
        """
        Gets database statistics.
        
        Returns:
            Dictionary with collection counts
        """
        stats = {
            "novels": self.novels.count_documents({}),
            "chunks": self.chunks.count_documents({}),
            "backstories": self.backstories.count_documents({}),
            "analyses": self.analyses.count_documents({}),
            "evidence_dossiers": self.evidence_dossiers.count_documents({})
        }
        
        return stats
    
    def close(self):
        """Closes the MongoDB connection"""
        self.client.close()
        logger.info("Closed MongoDB connection")
