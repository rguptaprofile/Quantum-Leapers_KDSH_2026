"""
Pathway Document Ingestion Pipeline
Handles real-time ingestion of novels from various sources
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import os
from importlib import import_module
from loguru import logger

class PathwayUnavailableError(RuntimeError):
    """Raised when Pathway-dependent features are invoked without Pathway."""


_PATHWAY_MODULE: Optional[Any] = None


def _get_pathway() -> Any:
    """Lazily import Pathway and ensure it is the real package."""
    global _PATHWAY_MODULE

    if _PATHWAY_MODULE is not None:
        return _PATHWAY_MODULE

    try:
        import pathway as pathway_module  # type: ignore import-not-found
    except Exception as exc:  # pragma: no cover - environment dependent
        raise PathwayUnavailableError(
            "Pathway is required for streaming ingestion but is not installed. "
            "Install the official package from https://pathway.com/developers/."
        ) from exc

    required_attrs = ("io", "apply", "this", "now", "run")
    missing = [attr for attr in required_attrs if not hasattr(pathway_module, attr)]
    if missing:
        raise PathwayUnavailableError(
            "Detected the placeholder 'pathway' package (missing attributes: "
            f"{missing}). Follow https://pathway.com/developers/ to install the "
            "official build, or restrict yourself to the batch ingestion helpers."
        )

    _PATHWAY_MODULE = pathway_module
    return _PATHWAY_MODULE


def _ensure_pathway(feature_name: str) -> Any:
    """Return the Pathway module or raise a helpful error for the caller."""
    try:
        return _get_pathway()
    except PathwayUnavailableError as exc:
        raise RuntimeError(
            f"{feature_name} requires the official Pathway runtime. "
            "Pathway does not currently ship wheels for Windows, so the streaming "
            "helpers are unavailable on this platform. Please run ingestion via "
            "NovelIngestionPipeline.ingest_novel / ingest_from_directory instead, "
            "or install Pathway following https://pathway.com/troubleshooting/."
        ) from exc


PathwayTable = Any

from ..database.mongodb_client import MongoDBClient
from ..models.embeddings import EmbeddingModel


class NovelIngestionPipeline:
    """
    Pathway-based pipeline for ingesting and processing full-length novels.
    
    Features:
    - Real-time document streaming
    - Intelligent chunking with context preservation
    - Vector embedding generation
    - MongoDB persistence
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.db_client = MongoDBClient()
        self.embedding_model = EmbeddingModel(config)
        
        logger.info("Initializing Pathway Novel Ingestion Pipeline")
    
    def create_pipeline(self, input_path: str) -> PathwayTable:
        """
        Creates a Pathway pipeline for processing novels.
        
        Args:
            input_path: Path to directory containing novels or single novel file
            
        Returns:
            Pathway table with processed documents
        """
        pw = _ensure_pathway("NovelIngestionPipeline.create_pipeline")

        # Create input connector for file system
        documents = pw.io.fs.read(
            input_path,
            format="text",
            mode="streaming",  # Real-time updates
            autocommit_duration_ms=1000
        )
        
        # Add metadata
        documents = documents.select(
            *pw.this,
            novel_id=pw.this.path,
            ingested_at=pw.now()
        )
        
        logger.info(f"Created input stream from: {input_path}")
        
        return documents
    
    def chunk_documents(self, documents: PathwayTable) -> PathwayTable:
        """
        Applies hierarchical chunking strategy to preserve context.
        
        Args:
            documents: Pathway table with raw documents
            
        Returns:
            Pathway table with chunked documents
        """
        from .chunking_strategy import HierarchicalChunker
        
        pw = _ensure_pathway("NovelIngestionPipeline.chunk_documents")
        chunker = HierarchicalChunker(self.config)
        
        # Apply chunking using Pathway's map operation
        chunked = documents.select(
            *pw.this,
            chunks=pw.apply(chunker.chunk_text, pw.this.data)
        )
        
        # Flatten chunks into separate rows
        chunked = chunked.flatten(pw.this.chunks).select(
            novel_id=pw.this.novel_id,
            chunk_id=pw.apply(lambda idx: f"{pw.this.novel_id}_chunk_{idx}", pw.this._index),
            text=pw.this.chunks,
            metadata=pw.apply(chunker.extract_metadata, pw.this.chunks)
        )
        
        logger.info("Applied hierarchical chunking")
        
        return chunked
    
    def embed_chunks(self, chunks: PathwayTable) -> PathwayTable:
        """
        Generates vector embeddings for document chunks.
        
        Args:
            chunks: Pathway table with text chunks
            
        Returns:
            Pathway table with embeddings
        """
        pw = _ensure_pathway("NovelIngestionPipeline.embed_chunks")

        # Generate embeddings using Pathway's built-in embedder or custom model
        embedded = chunks.select(
            *pw.this,
            embedding=pw.apply(self.embedding_model.encode, pw.this.text)
        )
        
        logger.info("Generated embeddings for chunks")
        
        return embedded
    
    def persist_to_mongodb(self, data: PathwayTable):
        """
        Persists processed data to MongoDB in real-time.
        
        Args:
            data: Pathway table with processed documents
        """
        # Define output connector for MongoDB
        def write_to_mongo(row):
            """Write a single row to MongoDB"""
            document = {
                "novel_id": row["novel_id"],
                "chunk_id": row["chunk_id"],
                "text": row["text"],
                "embedding": row["embedding"].tolist() if hasattr(row["embedding"], "tolist") else row["embedding"],
                "metadata": row["metadata"],
                "ingested_at": row.get("ingested_at"),
            }
            
            self.db_client.upsert_chunk(document)
        
        pw = _ensure_pathway("NovelIngestionPipeline.persist_to_mongodb")

        # Apply write operation
        pw.io.subscribe(data, on_change=write_to_mongo)
        
        logger.info("Configured MongoDB persistence")
    
    def build_vector_index(self, embedded_chunks: PathwayTable):
        """
        Builds a vector index for semantic search using Pathway.
        
        Args:
            embedded_chunks: Pathway table with embeddings
            
        Returns:
            Pathway index for retrieval
        """
        _ensure_pathway("NovelIngestionPipeline.build_vector_index")

        try:
            indexing_module = import_module("pathway.stdlib.indexing")
            KNNIndex = getattr(indexing_module, "KNNIndex")
        except (ImportError, AttributeError) as exc:
            logger.warning(
                "Pathway KNNIndex unavailable (%s); skipping vector index creation.",
                exc
            )
            return None
        
        # Create KNN index
        index = KNNIndex(
            embedded_chunks.embedding,
            embedded_chunks,
            n_dimensions=self.embedding_model.dimension,
            n_neighbors=self.config["retrieval"]["top_k"]
        )
        
        logger.info("Built vector index for semantic search")
        
        return index
    
    def ingest_novel(
        self, 
        novel_path: str, 
        novel_id: str,
        metadata: Optional[Dict] = None
    ) -> Dict:
        """
        Complete ingestion pipeline for a single novel.
        
        Args:
            novel_path: Path to the novel text file
            novel_id: Unique identifier for the novel
            metadata: Optional metadata about the novel
            
        Returns:
            Dictionary with ingestion results
        """
        logger.info(f"Starting ingestion for novel: {novel_id}")
        
        try:
            # Read novel
            with open(novel_path, 'r', encoding='utf-8') as f:
                novel_text = f.read()
            
            # Store raw novel in MongoDB
            novel_doc = {
                "novel_id": novel_id,
                "text": novel_text,
                "metadata": metadata or {},
                "status": "processing"
            }
            self.db_client.store_novel(novel_doc)
            
            # Create Pathway pipeline
            # Note: For batch processing, we'll use direct processing
            # For streaming, use the pipeline methods above
            
            from .chunking_strategy import HierarchicalChunker
            chunker = HierarchicalChunker(self.config)
            
            # Chunk the text
            chunks = chunker.chunk_text(novel_text)
            logger.info(f"Created {len(chunks)} chunks")
            
            # Generate embeddings
            embeddings = self.embedding_model.encode_batch([chunk["text"] for chunk in chunks])
            
            # Prepare documents for storage
            chunk_documents = []
            for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunk_doc = {
                    "novel_id": novel_id,
                    "chunk_id": f"{novel_id}_chunk_{idx}",
                    "text": chunk["text"],
                    "embedding": embedding.tolist(),
                    "metadata": chunk["metadata"],
                    "chunk_index": idx
                }
                chunk_documents.append(chunk_doc)
            
            # Batch insert to MongoDB
            self.db_client.store_chunks(chunk_documents)
            
            # Update novel status
            self.db_client.update_novel_status(novel_id, "completed")
            
            logger.info(f"Successfully ingested novel: {novel_id}")
            
            return {
                "novel_id": novel_id,
                "status": "success",
                "chunks_created": len(chunks),
                "message": "Novel ingested successfully"
            }
            
        except Exception as e:
            logger.error(f"Error ingesting novel {novel_id}: {str(e)}")
            self.db_client.update_novel_status(novel_id, "failed")
            raise
    
    def ingest_from_directory(
        self, 
        directory_path: str,
        file_pattern: str = "*.txt"
    ) -> List[Dict]:
        """
        Ingests multiple novels from a directory.
        
        Args:
            directory_path: Path to directory containing novels
            file_pattern: Glob pattern for novel files
            
        Returns:
            List of ingestion results
        """
        import glob
        
        novel_files = glob.glob(os.path.join(directory_path, file_pattern))
        results = []
        
        for novel_file in novel_files:
            novel_id = os.path.splitext(os.path.basename(novel_file))[0]
            result = self.ingest_novel(novel_file, novel_id)
            results.append(result)
        
        logger.info(f"Ingested {len(results)} novels from directory")
        
        return results
    
    def create_streaming_pipeline(self, watch_directory: str):
        """
        Creates a continuously running pipeline that watches for new novels.
        
        Args:
            watch_directory: Directory to watch for new files
        """
        logger.info(f"Starting streaming pipeline for: {watch_directory}")
        
        pw = _ensure_pathway("NovelIngestionPipeline.create_streaming_pipeline")

        # Create input stream
        documents = self.create_pipeline(watch_directory)
        
        # Apply transformations
        chunked = self.chunk_documents(documents)
        embedded = self.embed_chunks(chunked)
        
        # Persist to MongoDB
        self.persist_to_mongodb(embedded)
        
        # Build and maintain vector index
        index = self.build_vector_index(embedded)
        
        # Run the pipeline
        pw.run()
        
        logger.info("Streaming pipeline completed")
