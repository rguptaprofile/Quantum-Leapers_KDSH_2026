"""
Contradiction Detector
Detects explicit and implicit contradictions between backstory and narrative
"""

from typing import Dict, List
from loguru import logger

from ..models.llm_interface import LLMInterface


class ContradictionDetector:
    """
    Detects contradictions at multiple levels.
    
    Features:
    - Explicit fact contradictions
    - Implicit logical contradictions
    - Timeline inconsistencies
    - Character trait contradictions
    - World-building rule violations
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.llm = LLMInterface(config)
        
        self.sensitivity = config.get("reasoning", {}).get("stages", [{}])[3].get(
            "sensitivity", "high"
        )
        
        logger.info(f"Initialized Contradiction Detector (sensitivity: {self.sensitivity})")
    
    def detect_contradictions(
        self,
        claim_analyses: List[Dict],
        backstory: Dict,
        novel_id: str
    ) -> Dict:
        """
        Detects various types of contradictions.
        
        Args:
            claim_analyses: List of claim consistency analyses
            backstory: Original backstory
            novel_id: ID of the novel
            
        Returns:
            Dictionary with detected contradictions
        """
        logger.info("Detecting contradictions")
        
        contradictions = {
            "explicit_contradictions": [],
            "implicit_contradictions": [],
            "timeline_contradictions": [],
            "character_contradictions": [],
            "severity_scores": {}
        }
        
        # Extract contradicted claims
        contradicted = [c for c in claim_analyses if not c["is_consistent"]]
        
        # Categorize contradictions
        for claim_analysis in contradicted:
            contradiction_type = self._categorize_contradiction(claim_analysis)
            severity = self._assess_severity(claim_analysis)
            
            contradiction = {
                "claim_id": claim_analysis["claim_id"],
                "claim_text": claim_analysis["claim_text"],
                "reasoning": claim_analysis["reasoning"],
                "confidence": claim_analysis["confidence"],
                "severity": severity,
                "evidence": claim_analysis.get("key_evidence_against", [])
            }
            
            if contradiction_type == "explicit":
                contradictions["explicit_contradictions"].append(contradiction)
            elif contradiction_type == "timeline":
                contradictions["timeline_contradictions"].append(contradiction)
            elif contradiction_type == "character":
                contradictions["character_contradictions"].append(contradiction)
            else:
                contradictions["implicit_contradictions"].append(contradiction)
            
            contradictions["severity_scores"][claim_analysis["claim_id"]] = severity
        
        # Detect cross-claim contradictions
        cross_claim = self._detect_cross_claim_contradictions(claim_analyses)
        contradictions["cross_claim_contradictions"] = cross_claim
        
        logger.info(f"Detected {len(contradicted)} contradictions")
        
        return contradictions
    
    def _categorize_contradiction(self, claim_analysis: Dict) -> str:
        """
        Categorizes the type of contradiction.
        
        Args:
            claim_analysis: Claim analysis result
            
        Returns:
            Category string
        """
        claim_text = claim_analysis["claim_text"].lower()
        reasoning = claim_analysis.get("reasoning", "").lower()
        
        # Check for explicit fact contradiction
        if any(word in reasoning for word in ["explicitly states", "directly says", "clearly mentions"]):
            return "explicit"
        
        # Check for timeline contradiction
        if any(word in claim_text for word in ["age", "when", "time", "years", "before", "after"]):
            if any(word in reasoning for word in ["timeline", "chronology", "sequence", "age"]):
                return "timeline"
        
        # Check for character trait contradiction
        if any(word in claim_text for word in ["personality", "trait", "characteristic", "nature"]):
            return "character"
        
        # Default to implicit
        return "implicit"
    
    def _assess_severity(self, claim_analysis: Dict) -> float:
        """
        Assesses the severity of a contradiction.
        
        Args:
            claim_analysis: Claim analysis result
            
        Returns:
            Severity score (0-1)
        """
        # Base severity on confidence
        base_severity = claim_analysis["confidence"]
        
        # Increase severity for explicit contradictions
        if "explicit" in claim_analysis.get("reasoning", "").lower():
            base_severity = min(1.0, base_severity * 1.2)
        
        # Increase severity if multiple contradicting evidence items
        contradict_count = claim_analysis.get("contradicting_evidence_count", 0)
        if contradict_count > 2:
            base_severity = min(1.0, base_severity * 1.1)
        
        return base_severity
    
    def _detect_cross_claim_contradictions(
        self,
        claim_analyses: List[Dict]
    ) -> List[Dict]:
        """
        Detects contradictions between multiple claims.
        
        Args:
            claim_analyses: List of all claim analyses
            
        Returns:
            List of cross-claim contradictions
        """
        cross_claim = []
        
        # Look for logically inconsistent claims that are both marked consistent
        consistent_claims = [c for c in claim_analyses if c["is_consistent"]]
        
        # Simple check: compare pairs of claims for logical consistency
        # In production, this would use more sophisticated reasoning
        
        for i, claim1 in enumerate(consistent_claims):
            for claim2 in consistent_claims[i+1:]:
                # Check for obvious contradictions in claim text
                if self._claims_contradict(claim1["claim_text"], claim2["claim_text"]):
                    cross_claim.append({
                        "claim_id_1": claim1["claim_id"],
                        "claim_id_2": claim2["claim_id"],
                        "claim_text_1": claim1["claim_text"],
                        "claim_text_2": claim2["claim_text"],
                        "reasoning": "Claims appear to contradict each other despite both being marked consistent"
                    })
        
        return cross_claim
    
    def _claims_contradict(self, claim1: str, claim2: str) -> bool:
        """
        Checks if two claims contradict each other (simplified heuristic).
        
        Args:
            claim1: First claim text
            claim2: Second claim text
            
        Returns:
            True if claims appear to contradict
        """
        # This is a simplified heuristic
        # In production, use LLM for proper logical analysis
        
        claim1_lower = claim1.lower()
        claim2_lower = claim2.lower()
        
        # Look for negation patterns
        negations = ["not", "never", "no", "neither", "without"]
        
        # Simple check: if one contains negation and they share keywords
        claim1_has_negation = any(neg in claim1_lower for neg in negations)
        claim2_has_negation = any(neg in claim2_lower for neg in negations)
        
        if claim1_has_negation != claim2_has_negation:
            # Extract keywords
            keywords1 = set(claim1_lower.split())
            keywords2 = set(claim2_lower.split())
            
            # If they share significant keywords, might be contradictory
            common = keywords1 & keywords2
            if len(common) > 3:
                return True
        
        return False
    
    def has_critical_contradictions(self, contradictions: Dict) -> bool:
        """
        Determines if there are critical contradictions that would lead to rejection.
        
        Args:
            contradictions: Dictionary with detected contradictions
            
        Returns:
            True if critical contradictions exist
        """
        # Check for high-severity explicit contradictions
        for contradiction in contradictions.get("explicit_contradictions", []):
            if contradiction["severity"] > 0.8:
                return True
        
        # Check for timeline contradictions (usually critical)
        if contradictions.get("timeline_contradictions"):
            if any(c["severity"] > 0.7 for c in contradictions["timeline_contradictions"]):
                return True
        
        # Check total number of contradictions
        total_contradictions = (
            len(contradictions.get("explicit_contradictions", [])) +
            len(contradictions.get("implicit_contradictions", [])) +
            len(contradictions.get("timeline_contradictions", [])) +
            len(contradictions.get("character_contradictions", []))
        )
        
        # If more than 30% of claims are contradicted, it's critical
        # This would need the total claim count passed in
        
        return False
