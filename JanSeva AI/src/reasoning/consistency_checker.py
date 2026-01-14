"""
Consistency Checker
Determines if claims are consistent with narrative evidence
"""

from typing import Dict, List
from loguru import logger

from ..models.llm_interface import LLMInterface


class ConsistencyChecker:
    """
    Checks consistency between claims and evidence.
    
    Features:
    - Weighs supporting vs contradicting evidence
    - Handles ambiguity and narrative perspective
    - Considers character development over time
    - Detects implicit contradictions
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.llm = LLMInterface(config)
        
        self.support_threshold = config.get("evidence", {}).get(
            "support_vs_contradict_threshold", 0.3
        )
        
        logger.info("Initialized Consistency Checker")
    
    def check_claim_consistency(
        self,
        claim: Dict,
        evidence_items: List[Dict]
    ) -> Dict:
        """
        Checks if a claim is consistent with its evidence.
        
        Args:
            claim: Claim dictionary
            evidence_items: List of evidence for this claim
            
        Returns:
            Consistency analysis for the claim
        """
        claim_text = claim["text"]
        
        # Separate supporting and contradicting evidence
        supporting = [e for e in evidence_items 
                     if e["evidence_type"] in ["explicit_support", "implicit_support"]]
        contradicting = [e for e in evidence_items
                        if e["evidence_type"] in ["explicit_contradiction", "implicit_contradiction"]]
        
        logger.debug(f"Checking consistency: {len(supporting)} supporting, {len(contradicting)} contradicting")
        
        # Quick decision for clear cases
        if not contradicting and supporting:
            return {
                "claim_id": claim["claim_id"],
                "claim_text": claim_text,
                "is_consistent": True,
                "confidence": min(0.95, max(e["confidence"] for e in supporting)),
                "reasoning": "Strong supporting evidence with no contradictions",
                "supporting_evidence_count": len(supporting),
                "contradicting_evidence_count": 0,
                "key_evidence_for": [e["evidence_id"] for e in supporting[:3]],
                "key_evidence_against": []
            }
        
        if not supporting and contradicting:
            return {
                "claim_id": claim["claim_id"],
                "claim_text": claim_text,
                "is_consistent": False,
                "confidence": min(0.95, max(e["confidence"] for e in contradicting)),
                "reasoning": "Clear contradicting evidence with no support",
                "supporting_evidence_count": 0,
                "contradicting_evidence_count": len(contradicting),
                "key_evidence_for": [],
                "key_evidence_against": [e["evidence_id"] for e in contradicting[:3]]
            }
        
        if not supporting and not contradicting:
            return {
                "claim_id": claim["claim_id"],
                "claim_text": claim_text,
                "is_consistent": True,  # Assume consistent if no evidence
                "confidence": 0.5,
                "reasoning": "No clear evidence found, defaulting to consistent",
                "supporting_evidence_count": 0,
                "contradicting_evidence_count": 0,
                "key_evidence_for": [],
                "key_evidence_against": []
            }
        
        # Complex case: both supporting and contradicting evidence
        # Use LLM for nuanced analysis
        result = self._analyze_conflicting_evidence(
            claim=claim,
            supporting=supporting,
            contradicting=contradicting
        )
        
        return result
    
    def _analyze_conflicting_evidence(
        self,
        claim: Dict,
        supporting: List[Dict],
        contradicting: List[Dict]
    ) -> Dict:
        """
        Analyzes conflicting evidence using LLM.
        
        Args:
            claim: Claim dictionary
            supporting: Supporting evidence items
            contradicting: Contradicting evidence items
            
        Returns:
            Consistency analysis
        """
        # Format evidence for LLM
        supporting_text = self._format_evidence_list(supporting)
        contradicting_text = self._format_evidence_list(contradicting)
        
        # Use LLM to analyze
        try:
            result = self.llm.generate_with_template(
                template_name="consistency_analysis",
                variables={
                    "claim": claim["text"],
                    "supporting_evidence": supporting_text,
                    "contradicting_evidence": contradicting_text
                },
                return_json=True
            )
            
            # Add counts
            result["claim_id"] = claim["claim_id"]
            result["claim_text"] = claim["text"]
            result["supporting_evidence_count"] = len(supporting)
            result["contradicting_evidence_count"] = len(contradicting)
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing conflicting evidence: {e}")
            
            # Fallback: use heuristic
            return self._heuristic_consistency_check(claim, supporting, contradicting)
    
    def _heuristic_consistency_check(
        self,
        claim: Dict,
        supporting: List[Dict],
        contradicting: List[Dict]
    ) -> Dict:
        """
        Fallback heuristic for consistency checking.
        
        Args:
            claim: Claim dictionary
            supporting: Supporting evidence
            contradicting: Contradicting evidence
            
        Returns:
            Consistency analysis
        """
        # Weight explicit evidence more than implicit
        support_score = 0
        for e in supporting:
            weight = 1.0 if "explicit" in e["evidence_type"] else 0.5
            support_score += e["confidence"] * weight
        
        contradict_score = 0
        for e in contradicting:
            weight = 1.0 if "explicit" in e["evidence_type"] else 0.5
            contradict_score += e["confidence"] * weight
        
        # Normalize
        total = support_score + contradict_score
        if total > 0:
            support_ratio = support_score / total
        else:
            support_ratio = 0.5
        
        # Decision
        is_consistent = support_ratio > (0.5 + self.support_threshold)
        confidence = abs(support_ratio - 0.5) * 2  # Convert to 0-1 scale
        
        return {
            "claim_id": claim["claim_id"],
            "claim_text": claim["text"],
            "is_consistent": is_consistent,
            "confidence": confidence,
            "reasoning": f"Support score: {support_score:.2f}, Contradict score: {contradict_score:.2f}",
            "supporting_evidence_count": len(supporting),
            "contradicting_evidence_count": len(contradicting),
            "key_evidence_for": [e["evidence_id"] for e in supporting[:3]],
            "key_evidence_against": [e["evidence_id"] for e in contradicting[:3]]
        }
    
    def _format_evidence_list(self, evidence_items: List[Dict]) -> str:
        """
        Formats evidence list for LLM prompt.
        
        Args:
            evidence_items: List of evidence items
            
        Returns:
            Formatted string
        """
        if not evidence_items:
            return "No evidence found."
        
        lines = []
        for i, evidence in enumerate(evidence_items, 1):
            lines.append(f"\nEvidence {i} (Confidence: {evidence['confidence']:.2f}):")
            lines.append(f"Type: {evidence['evidence_type']}")
            lines.append(f"Excerpt: {evidence['excerpt'][:300]}...")
            lines.append(f"Reasoning: {evidence['reasoning']}")
        
        return "\n".join(lines)
    
    def aggregate_consistency(
        self,
        claim_analyses: List[Dict]
    ) -> Dict:
        """
        Aggregates consistency results across all claims.
        
        Args:
            claim_analyses: List of claim consistency analyses
            
        Returns:
            Aggregated consistency summary
        """
        total_claims = len(claim_analyses)
        consistent_claims = sum(1 for c in claim_analyses if c["is_consistent"])
        contradicted_claims = sum(1 for c in claim_analyses if not c["is_consistent"])
        
        # Calculate weighted confidence
        if claim_analyses:
            avg_confidence = sum(c["confidence"] for c in claim_analyses) / len(claim_analyses)
        else:
            avg_confidence = 0.0
        
        # Identify critical contradictions (high confidence contradictions)
        critical_contradictions = [
            c["claim_text"] for c in claim_analyses
            if not c["is_consistent"] and c["confidence"] > 0.7
        ]
        
        # Identify strong support (high confidence consistent)
        strong_support = [
            c["claim_text"] for c in claim_analyses
            if c["is_consistent"] and c["confidence"] > 0.7
        ]
        
        summary = {
            "total_claims": total_claims,
            "consistent_claims": consistent_claims,
            "contradicted_claims": contradicted_claims,
            "ambiguous_claims": total_claims - consistent_claims - contradicted_claims,
            "average_confidence": avg_confidence,
            "critical_contradictions": critical_contradictions,
            "strong_support": strong_support
        }
        
        return summary
