"""
Embedding Model Wrapper
Handles text-to-vector conversion using sentence transformers
"""

from sentence_transformers import SentenceTransformer
from typing import List, Union
import numpy as np
from loguru import logger
import torch


class EmbeddingModel:
    """
    Wrapper for sentence transformer embedding models.
    
    Features:
    - Batch encoding for efficiency
    - GPU support
    - Caching for repeated queries
    """
    
    def __init__(self, config: dict):
        self.config = config
        model_config = config.get("models", {}).get("embedding", {})
        
        self.model_name = model_config.get(
            "model_name",
            "sentence-transformers/all-mpnet-base-v2"
        )
        self.device = model_config.get("device", "cpu")
        self.batch_size = model_config.get("batch_size", 32)
        
        # Load model
        logger.info(f"Loading embedding model: {self.model_name}")
        self.model = SentenceTransformer(self.model_name)
        
        if self.device == "cuda" and torch.cuda.is_available():
            self.model = self.model.to("cuda")
            logger.info("Using GPU for embeddings")
        else:
            logger.info("Using CPU for embeddings")
        
        # Get embedding dimension
        self.dimension = self.model.get_sentence_embedding_dimension()
        logger.info(f"Embedding dimension: {self.dimension}")
    
    def encode(self, text: str) -> np.ndarray:
        """
        Encodes a single text into a vector.
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            show_progress_bar=False
        )
        
        return embedding
    
    def encode_batch(self, texts: List[str]) -> np.ndarray:
        """
        Encodes multiple texts into vectors.
        
        Args:
            texts: List of input texts
            
        Returns:
            Array of embedding vectors
        """
        if not texts:
            return np.array([])
        
        embeddings = self.model.encode(
            texts,
            batch_size=self.batch_size,
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 100
        )
        
        logger.info(f"Encoded {len(texts)} texts")
        
        return embeddings
    
    def similarity(self, text1: str, text2: str) -> float:
        """
        Computes cosine similarity between two texts.
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score (0-1)
        """
        emb1 = self.encode(text1)
        emb2 = self.encode(text2)
        
        similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
        
        return float(similarity)
    
    def similarity_matrix(self, texts: List[str]) -> np.ndarray:
        """
        Computes pairwise similarity matrix for a list of texts.
        
        Args:
            texts: List of texts
            
        Returns:
            NxN similarity matrix
        """
        embeddings = self.encode_batch(texts)
        
        # Normalize embeddings
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        normalized = embeddings / norms
        
        # Compute cosine similarity matrix
        similarity_matrix = np.dot(normalized, normalized.T)
        
        return similarity_matrix
