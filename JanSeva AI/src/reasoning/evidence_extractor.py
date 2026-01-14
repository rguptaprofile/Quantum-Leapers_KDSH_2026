"""
Evidence Extractor
Finds and extracts relevant textual evidence for claims
"""

from typing import Dict, List, Optional
from loguru import logger
import uuid

from ..models.llm_interface import LLMInterface
from ..pathway_pipeline.vector_store import PathwayVectorStore


class EvidenceExtractor:
    """
    Extracts evidence from narrative text to support or contradict claims.
    
    Features:
    - Semantic search for relevant passages
    - Multi-hop reasoning for implicit evidence
    - Evidence quality scoring
    - Context expansion
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.llm = LLMInterface(config)
        self.vector_store = PathwayVectorStore(config)
        
        evidence_config = config.get("evidence", {})
        self.min_confidence = evidence_config.get("min_confidence", 0.6)
        self.max_evidence_per_claim = evidence_config.get("max_evidence_per_claim", 5)
        self.context_expansion = evidence_config.get("context_expansion_sentences", 3)
        
        retrieval_config = config.get("retrieval", {})
        self.top_k = retrieval_config.get("max_retrieval_per_claim", 15)
        
        logger.info("Initialized Evidence Extractor")
    
    def extract_evidence_for_claims(
        self,
        claims: List[Dict],
        novel_id: str
    ) -> List[Dict]:
        """
        Extracts evidence for all claims.
        
        Args:
            claims: List of claim dictionaries
            novel_id: ID of the novel
            
        Returns:
            List of evidence items
        """
        logger.info(f"Extracting evidence for {len(claims)} claims")
        
        all_evidence = []
        
        for claim in claims:
            claim_evidence = self.extract_evidence_for_claim(
                claim,
                novel_id
            )
            all_evidence.extend(claim_evidence)
        
        logger.info(f"Extracted {len(all_evidence)} evidence items")
        
        return all_evidence
    
    def extract_evidence_for_claim(
        self,
        claim: Dict,
        novel_id: str
    ) -> List[Dict]:
        """
        Extracts evidence for a single claim.
        
        Args:
            claim: Claim dictionary
            novel_id: ID of the novel
            
        Returns:
            List of evidence items for this claim
        """
        claim_text = claim["text"]
        claim_id = claim["claim_id"]
        
        logger.debug(f"Extracting evidence for claim: {claim_text[:50]}...")
        
        # Step 1: Semantic search for relevant chunks
        relevant_chunks = self._retrieve_relevant_chunks(claim_text, novel_id)
        
        if not relevant_chunks:
            logger.warning(f"No relevant chunks found for claim: {claim_id}")
            return []
        
        # Step 2: Analyze each chunk for evidence
        evidence_items = []
        
        for chunk in relevant_chunks[:self.top_k]:
            evidence = self._analyze_chunk_for_evidence(
                claim=claim,
                chunk=chunk,
                novel_id=novel_id
            )
            
            if evidence and evidence["confidence"] >= self.min_confidence:
                evidence_items.append(evidence)
            
            # Stop if we have enough evidence
            if len(evidence_items) >= self.max_evidence_per_claim:
                break
        
        # Step 3: Multi-hop reasoning for implicit evidence
        if len(evidence_items) < self.max_evidence_per_claim:
            implicit_evidence = self._find_implicit_evidence(
                claim=claim,
                novel_id=novel_id,
                existing_evidence=evidence_items
            )
            evidence_items.extend(implicit_evidence)
        
        # Limit and sort by confidence
        evidence_items.sort(key=lambda x: x["confidence"], reverse=True)
        evidence_items = evidence_items[:self.max_evidence_per_claim]
        
        logger.debug(f"Found {len(evidence_items)} evidence items for claim")
        
        return evidence_items
    
    def _retrieve_relevant_chunks(
        self,
        query: str,
        novel_id: str
    ) -> List[Dict]:
        """
        Retrieves relevant chunks using semantic search.
        
        Args:
            query: Search query (claim text)
            novel_id: ID of the novel
            
        Returns:
            List of relevant chunks
        """
        # Generate multiple query variations for better retrieval
        query_variations = [query]
        
        # Add keyword-based query
        keywords = self._extract_keywords(query)
        if keywords:
            query_variations.append(" ".join(keywords))
        
        # Use multi-query search
        results = self.vector_store.multi_query_search(
            queries=query_variations,
            novel_id=novel_id,
            aggregation="max"
        )
        
        return results
    
    def _analyze_chunk_for_evidence(
        self,
        claim: Dict,
        chunk: Dict,
        novel_id: str
    ) -> Optional[Dict]:
        """
        Analyzes a chunk to determine if it provides evidence for the claim.
        
        Args:
            claim: Claim dictionary
            chunk: Chunk dictionary with text
            novel_id: ID of the novel
            
        Returns:
            Evidence dictionary or None
        """
        # Expand context
        expanded_text = chunk.get("expanded_text", chunk["text"])
        
        # Use LLM to analyze evidence
        try:
            result = self.llm.generate_with_template(
                template_name="evidence_extraction",
                variables={
                    "excerpt": expanded_text,
                    "claim": claim["text"]
                },
                return_json=True
            )
            
            # Check relevance threshold
            if result.get("relevance_score", 0) < 0.5:
                return None
            
            # Create evidence item
            evidence = {
                "evidence_id": f"evidence_{uuid.uuid4().hex[:8]}",
                "claim_id": claim["claim_id"],
                "chunk_id": chunk["chunk_id"],
                "excerpt": expanded_text,
                "evidence_type": result.get("evidence_type", "neutral"),
                "relevance_score": result.get("relevance_score", 0.0),
                "reasoning": result.get("reasoning", ""),
                "key_phrases": result.get("key_phrases", []),
                "confidence": result.get("confidence", 0.0)
            }
            
            return evidence
            
        except Exception as e:
            logger.error(f"Error analyzing chunk for evidence: {e}")
            return None
    
    def _find_implicit_evidence(
        self,
        claim: Dict,
        novel_id: str,
        existing_evidence: List[Dict]
    ) -> List[Dict]:
        """
        Finds implicit evidence through multi-hop reasoning.
        
        Args:
            claim: Claim dictionary
            novel_id: ID of the novel
            existing_evidence: Already found evidence
            
        Returns:
            List of additional implicit evidence
        """
        # If we already have explicit evidence, skip implicit search
        if any(e["evidence_type"] in ["explicit_support", "explicit_contradiction"] 
               for e in existing_evidence):
            return []
        
        # Multi-hop: Look for related claims that might imply this one
        # This is a simplified version; a full implementation would be more sophisticated
        
        implicit_evidence = []
        
        # Example: If claim is about character's emotion, look for evidence of actions
        # that would lead to that emotion
        
        # For now, return empty - this would be expanded in production
        return implicit_evidence
    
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
        stopwords = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
            "is", "was", "were", "be", "been", "being", "have", "has", "had",
            "do", "does", "did", "will", "would", "could", "should"
        }
        
        keywords = [w for w in words if w not in stopwords and len(w) > 3]
        
        return keywords[:10]
    
    def get_supporting_evidence(
        self,
        evidence_items: List[Dict]
    ) -> List[Dict]:
        """
        Filters evidence to get only supporting items.
        
        Args:
            evidence_items: List of all evidence
            
        Returns:
            List of supporting evidence
        """
        supporting = [
            e for e in evidence_items
            if e["evidence_type"] in ["explicit_support", "implicit_support"]
        ]
        
        return supporting
    
    def get_contradicting_evidence(
        self,
        evidence_items: List[Dict]
    ) -> List[Dict]:
        """
        Filters evidence to get only contradicting items.
        
        Args:
            evidence_items: List of all evidence
            
        Returns:
            List of contradicting evidence
        """
        contradicting = [
            e for e in evidence_items
            if e["evidence_type"] in ["explicit_contradiction", "implicit_contradiction"]
        ]
        
        return contradicting
