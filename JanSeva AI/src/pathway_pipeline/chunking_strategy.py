"""
Hierarchical Chunking Strategy
Implements intelligent text chunking with context preservation
"""

from typing import List, Dict, Optional
import re
import importlib
from loguru import logger

try:
    spacy = importlib.import_module("spacy")
except ImportError:
    spacy = None


class HierarchicalChunker:
    """
    Advanced chunking strategy that preserves narrative context across multiple scales.
    
    Features:
    - Sentence-boundary aware splitting
    - Overlapping chunks for context continuity
    - Multiple granularity levels (sentence, paragraph, section)
    - Chapter and section detection
    - Character mention tracking
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.chunk_config = config.get("chunking", {})
        
        # Load spaCy model for sentence segmentation
        if spacy is None:
            logger.warning("spaCy not installed, using basic sentence splitting")
            self.nlp = None
        else:
            try:
                self.nlp = spacy.load("en_core_web_sm", disable=["ner", "parser"])
                self.nlp.add_pipe("sentencizer")
            except Exception:
                logger.warning("spaCy model not found, using basic sentence splitting")
                self.nlp = None
        
        # Chunk parameters
        self.chunk_size = self.chunk_config.get("chunk_size", 1000)
        self.chunk_overlap = self.chunk_config.get("chunk_overlap", 200)
        self.min_chunk_size = self.chunk_config.get("min_chunk_size", 100)
        
        logger.info(f"Initialized HierarchicalChunker (size={self.chunk_size}, overlap={self.chunk_overlap})")
    
    def detect_chapters(self, text: str) -> List[Dict]:
        """
        Detects chapter boundaries in the text.
        
        Args:
            text: Full novel text
            
        Returns:
            List of chapter boundaries with metadata
        """
        # Common chapter patterns
        chapter_patterns = [
            r'^Chapter\s+\d+',
            r'^CHAPTER\s+[IVXLCDM]+',
            r'^\d+\.',
            r'^[IVXLCDM]+\.',
            r'^Part\s+\d+',
        ]
        
        chapters = []
        lines = text.split('\n')
        
        for idx, line in enumerate(lines):
            line_stripped = line.strip()
            
            for pattern in chapter_patterns:
                if re.match(pattern, line_stripped):
                    chapters.append({
                        "line_index": idx,
                        "title": line_stripped,
                        "position": text[:sum(len(l) + 1 for l in lines[:idx])].count(' ')
                    })
                    break
        
        if chapters:
            logger.info(f"Detected {len(chapters)} chapters")
        
        return chapters
    
    def split_into_sentences(self, text: str) -> List[str]:
        """
        Splits text into sentences using spaCy or fallback regex.
        
        Args:
            text: Text to split
            
        Returns:
            List of sentences
        """
        if self.nlp:
            doc = self.nlp(text)
            sentences = [sent.text.strip() for sent in doc.sents]
        else:
            # Fallback: simple sentence splitting
            sentences = re.split(r'(?<=[.!?])\s+', text)
            sentences = [s.strip() for s in sentences if s.strip()]
        
        return sentences
    
    def create_overlapping_chunks(
        self, 
        sentences: List[str], 
        chunk_size: int,
        overlap: int
    ) -> List[Dict]:
        """
        Creates overlapping chunks from sentences.
        
        Args:
            sentences: List of sentences
            chunk_size: Target chunk size in characters
            overlap: Overlap size in characters
            
        Returns:
            List of chunk dictionaries
        """
        chunks = []
        current_chunk = []
        current_size = 0
        start_idx = 0
        
        for idx, sentence in enumerate(sentences):
            sentence_len = len(sentence)
            
            # Check if adding this sentence exceeds chunk size
            if current_size + sentence_len > chunk_size and current_chunk:
                # Create chunk
                chunk_text = ' '.join(current_chunk)
                chunks.append({
                    "text": chunk_text,
                    "metadata": {
                        "start_sentence": start_idx,
                        "end_sentence": idx - 1,
                        "char_count": len(chunk_text),
                        "sentence_count": len(current_chunk)
                    }
                })
                
                # Calculate overlap: keep last few sentences
                overlap_size = 0
                overlap_sentences = []
                for sent in reversed(current_chunk):
                    if overlap_size + len(sent) <= overlap:
                        overlap_sentences.insert(0, sent)
                        overlap_size += len(sent)
                    else:
                        break
                
                # Start new chunk with overlap
                current_chunk = overlap_sentences
                current_size = overlap_size
                start_idx = idx - len(overlap_sentences)
            
            current_chunk.append(sentence)
            current_size += sentence_len + 1  # +1 for space
        
        # Add final chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "start_sentence": start_idx,
                    "end_sentence": len(sentences) - 1,
                    "char_count": len(chunk_text),
                    "sentence_count": len(current_chunk)
                }
            })
        
        return chunks
    
    def extract_metadata(self, chunk_text: str) -> Dict:
        """
        Extracts metadata from a chunk.
        
        Args:
            chunk_text: Text of the chunk
            
        Returns:
            Dictionary of metadata
        """
        metadata = {
            "char_count": len(chunk_text),
            "word_count": len(chunk_text.split()),
        }
        
        # Detect potential character names (capitalized words)
        if self.nlp:
            doc = self.nlp(chunk_text)
            # Simple heuristic: proper nouns
            proper_nouns = [token.text for token in doc if token.pos_ == "PROPN"]
            metadata["potential_entities"] = list(set(proper_nouns))[:10]  # Limit to 10
        
        # Detect dialogue
        dialogue_count = chunk_text.count('"') // 2
        metadata["dialogue_count"] = dialogue_count
        metadata["has_dialogue"] = dialogue_count > 0
        
        return metadata
    
    def chunk_text(self, text: str) -> List[Dict]:
        """
        Main chunking method with hierarchical strategy.
        
        Args:
            text: Full text to chunk
            
        Returns:
            List of chunk dictionaries with text and metadata
        """
        logger.info("Starting hierarchical chunking")
        
        # Detect chapters
        chapters = self.detect_chapters(text)
        
        # Split into sentences
        sentences = self.split_into_sentences(text)
        logger.info(f"Split into {len(sentences)} sentences")
        
        # Create overlapping chunks
        chunks = self.create_overlapping_chunks(
            sentences,
            self.chunk_size,
            self.chunk_overlap
        )
        
        # Enrich chunks with chapter information
        if chapters:
            self._add_chapter_info(chunks, chapters, text)
        
        # Extract additional metadata
        for chunk in chunks:
            additional_metadata = self.extract_metadata(chunk["text"])
            chunk["metadata"].update(additional_metadata)
        
        logger.info(f"Created {len(chunks)} chunks")
        
        return chunks
    
    def _add_chapter_info(self, chunks: List[Dict], chapters: List[Dict], full_text: str):
        """
        Adds chapter information to chunks based on position.
        
        Args:
            chunks: List of chunks
            chapters: List of detected chapters
            full_text: Original full text
        """
        # Calculate character positions for each chunk
        for chunk in chunks:
            # Find approximate position in text
            chunk_start = full_text.find(chunk["text"][:50])
            
            if chunk_start != -1:
                # Find which chapter this belongs to
                for i, chapter in enumerate(chapters):
                    if i < len(chapters) - 1:
                        if chapters[i]["position"] <= chunk_start < chapters[i + 1]["position"]:
                            chunk["metadata"]["chapter"] = chapter["title"]
                            chunk["metadata"]["chapter_index"] = i
                            break
                    else:
                        # Last chapter
                        if chapters[i]["position"] <= chunk_start:
                            chunk["metadata"]["chapter"] = chapter["title"]
                            chunk["metadata"]["chapter_index"] = i
    
    def get_context_window(
        self, 
        chunks: List[Dict], 
        target_index: int, 
        window_size: int = 2
    ) -> str:
        """
        Gets surrounding context for a specific chunk.
        
        Args:
            chunks: List of all chunks
            target_index: Index of target chunk
            window_size: Number of chunks before/after to include
            
        Returns:
            Combined text with context
        """
        start_idx = max(0, target_index - window_size)
        end_idx = min(len(chunks), target_index + window_size + 1)
        
        context_chunks = chunks[start_idx:end_idx]
        context_text = ' '.join(chunk["text"] for chunk in context_chunks)
        
        return context_text
