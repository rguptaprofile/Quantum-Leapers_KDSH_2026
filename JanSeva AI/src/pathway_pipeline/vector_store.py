"""
Pathway Vector Store Integration
Provides semantic search and retrieval capabilities
"""

from typing import List, Dict, Optional, Tuple
import numpy as np
from loguru import logger

from ..models.embeddings import EmbeddingModel
from ..database.mongodb_client import MongoDBClient


class PathwayVectorStore:
    """
    Vector store built on Pathway for real-time semantic retrieval.
    
    Features:
    - Real-time vector indexing
    - Semantic similarity search
    - Multi-query retrieval
    - Reranking support
    - Hybrid search (vector + keyword)
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.embedding_model = EmbeddingModel(config)
        self.db_client = MongoDBClient()
        
        self.top_k = config.get("retrieval", {}).get("top_k", 10)
        self.similarity_threshold = config.get("retrieval", {}).get("similarity_threshold", 0.7)
        
        logger.info("Initialized Pathway Vector Store")
    
    def search(
        self, 
        query: str, 
        novel_id: str,
        top_k: Optional[int] = None,
        filter_metadata: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Semantic search for relevant chunks.
        
        Args:
            query: Search query
            novel_id: ID of the novel to search in
            top_k: Number of results to return
            filter_metadata: Optional metadata filters
            
        Returns:
            List of relevant chunks with scores
        """
        top_k = top_k or self.top_k
        
        logger.info(f"Searching for: '{query[:50]}...' in novel: {novel_id}")
        
        # Generate query embedding
        query_embedding = self.embedding_model.encode(query)
        
        # Retrieve from MongoDB with vector search
        results = self.db_client.vector_search(
            novel_id=novel_id,
            query_embedding=query_embedding.tolist(),
            top_k=top_k,
            metadata_filter=filter_metadata
        )
        
        # Filter by similarity threshold
        filtered_results = [
            r for r in results 
            if r.get("similarity_score", 0) >= self.similarity_threshold
        ]
        
        logger.info(f"Found {len(filtered_results)} relevant chunks")
        
        return filtered_results
    
    def multi_query_search(
        self,
        queries: List[str],
        novel_id: str,
        aggregation: str = "max"
    ) -> List[Dict]:
        """
        Searches using multiple queries and aggregates results.
        
        Args:
            queries: List of query strings
            novel_id: ID of the novel
            aggregation: How to combine scores ("max", "mean", "sum")
            
        Returns:
            Aggregated search results
        """
        logger.info(f"Multi-query search with {len(queries)} queries")
        
        all_results = {}
        
        for query in queries:
            results = self.search(query, novel_id, top_k=self.top_k * 2)
            
            for result in results:
                chunk_id = result["chunk_id"]
                score = result["similarity_score"]
                
                if chunk_id not in all_results:
                    all_results[chunk_id] = {
                        "result": result,
                        "scores": []
                    }
                
                all_results[chunk_id]["scores"].append(score)
        
        # Aggregate scores
        aggregated = []
        for chunk_id, data in all_results.items():
            scores = data["scores"]
            
            if aggregation == "max":
                final_score = max(scores)
            elif aggregation == "mean":
                final_score = np.mean(scores)
            elif aggregation == "sum":
                final_score = sum(scores)
            else:
                final_score = max(scores)
            
            result = data["result"]
            result["similarity_score"] = final_score
            result["query_matches"] = len(scores)
            aggregated.append(result)
        
        # Sort by aggregated score
        aggregated.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        return aggregated[:self.top_k]
    
    def hybrid_search(
        self,
        query: str,
        novel_id: str,
        keywords: Optional[List[str]] = None,
        vector_weight: float = 0.7
    ) -> List[Dict]:
        """
        Combines vector search with keyword matching.
        
        Args:
            query: Semantic query
            novel_id: ID of the novel
            keywords: Optional explicit keywords to match
            vector_weight: Weight for vector score (0-1)
            
        Returns:
            Hybrid search results
        """
        # Vector search
        vector_results = self.search(query, novel_id)
        
        # Keyword search
        if keywords:
            keyword_results = self.db_client.keyword_search(
                novel_id=novel_id,
                keywords=keywords
            )
        else:
            # Extract keywords from query
            keywords = self._extract_keywords(query)
            keyword_results = self.db_client.keyword_search(
                novel_id=novel_id,
                keywords=keywords
            )
        
        # Combine results
        combined = {}
        
        for result in vector_results:
            chunk_id = result["chunk_id"]
            combined[chunk_id] = {
                "result": result,
                "vector_score": result["similarity_score"],
                "keyword_score": 0.0
            }
        
        for result in keyword_results:
            chunk_id = result["chunk_id"]
            keyword_score = result.get("match_score", 0.5)
            
            if chunk_id in combined:
                combined[chunk_id]["keyword_score"] = keyword_score
            else:
                combined[chunk_id] = {
                    "result": result,
                    "vector_score": 0.0,
                    "keyword_score": keyword_score
                }
        
        # Calculate hybrid score
        hybrid_results = []
        for chunk_id, data in combined.items():
            hybrid_score = (
                vector_weight * data["vector_score"] +
                (1 - vector_weight) * data["keyword_score"]
            )
            
            result = data["result"]
            result["hybrid_score"] = hybrid_score
            result["vector_score"] = data["vector_score"]
            result["keyword_score"] = data["keyword_score"]
            hybrid_results.append(result)
        
        # Sort by hybrid score
        hybrid_results.sort(key=lambda x: x["hybrid_score"], reverse=True)
        
        return hybrid_results[:self.top_k]
    
    def contextual_search(
        self,
        query: str,
        novel_id: str,
        context_window: int = 2
    ) -> List[Dict]:
        """
        Retrieves chunks with surrounding context.
        
        Args:
            query: Search query
            novel_id: ID of the novel
            context_window: Number of chunks before/after to include
            
        Returns:
            Results with expanded context
        """
        # Initial search
        results = self.search(query, novel_id)
        
        # Expand context for each result
        expanded_results = []
        
        for result in results:
            chunk_index = result.get("metadata", {}).get("chunk_index", -1)
            
            if chunk_index >= 0:
                # Get surrounding chunks
                context_chunks = self.db_client.get_chunk_range(
                    novel_id=novel_id,
                    start_index=max(0, chunk_index - context_window),
                    end_index=chunk_index + context_window + 1
                )
                
                # Combine texts
                context_texts = [c["text"] for c in context_chunks]
                expanded_text = ' '.join(context_texts)
                
                result["expanded_text"] = expanded_text
                result["context_chunks"] = len(context_chunks)
            
            expanded_results.append(result)
        
        return expanded_results
    
    def rerank_results(
        self,
        results: List[Dict],
        query: str,
        method: str = "cross_encoder"
    ) -> List[Dict]:
        """
        Reranks search results for better relevance.
        
        Args:
            results: Initial search results
            query: Original query
            method: Reranking method ("cross_encoder", "llm")
            
        Returns:
            Reranked results
        """
        if method == "cross_encoder":
            # Use a cross-encoder model for reranking
            from sentence_transformers import CrossEncoder
            
            try:
                model = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
                
                # Prepare pairs
                pairs = [[query, result["text"]] for result in results]
                
                # Get scores
                scores = model.predict(pairs)
                
                # Update results
                for result, score in zip(results, scores):
                    result["rerank_score"] = float(score)
                
                # Sort by rerank score
                results.sort(key=lambda x: x["rerank_score"], reverse=True)
                
                logger.info("Reranked results using cross-encoder")
                
            except Exception as e:
                logger.warning(f"Cross-encoder reranking failed: {e}")
        
        return results
    
    def _extract_keywords(self, text: str) -> List[str]:
        """
        Extracts important keywords from text.
        
        Args:
            text: Input text
            
        Returns:
            List of keywords
        """
        # Simple keyword extraction
        words = text.lower().split()
        
        # Remove common stopwords
        stopwords = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for"}
        keywords = [w for w in words if w not in stopwords and len(w) > 3]
        
        return keywords[:10]  # Limit to top 10
    
    def get_similar_chunks(
        self,
        chunk_id: str,
        novel_id: str,
        top_k: int = 5
    ) -> List[Dict]:
        """
        Finds chunks similar to a given chunk.
        
        Args:
            chunk_id: ID of the reference chunk
            novel_id: ID of the novel
            top_k: Number of similar chunks to return
            
        Returns:
            List of similar chunks
        """
        # Get the reference chunk
        ref_chunk = self.db_client.get_chunk(chunk_id)
        
        if not ref_chunk:
            return []
        
        # Use its embedding for search
        ref_embedding = ref_chunk.get("embedding", [])
        
        if not ref_embedding:
            return []
        
        # Find similar chunks
        results = self.db_client.vector_search(
            novel_id=novel_id,
            query_embedding=ref_embedding,
            top_k=top_k + 1  # +1 to exclude self
        )
        
        # Remove the reference chunk itself
        results = [r for r in results if r["chunk_id"] != chunk_id]
        
        return results[:top_k]
