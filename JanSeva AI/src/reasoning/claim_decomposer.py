"""
Claim Decomposer
Breaks backstories into atomic, verifiable claims
"""

from typing import Dict, List
from loguru import logger
import uuid

from ..models.llm_interface import LLMInterface


class ClaimDecomposer:
    """
    Decomposes complex character backstories into atomic claims.
    
    Features:
    - Breaks down compound statements
    - Identifies temporal relationships
    - Detects logical dependencies
    - Categorizes claim types
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.llm = LLMInterface(config)
        
        self.max_claims = config.get("reasoning", {}).get("stages", [{}])[0].get("max_atomic_claims", 20)
        
        logger.info("Initialized Claim Decomposer")
    
    def decompose(self, backstory: Dict) -> Dict:
        """
        Decomposes a backstory into atomic claims.
        
        Args:
            backstory: Backstory dictionary with character information
            
        Returns:
            Dictionary with claims and dependencies
        """
        logger.info("Decomposing backstory into atomic claims")
        
        # Format backstory for LLM
        backstory_text = self._format_backstory(backstory)
        
        # Use LLM to decompose
        result = self.llm.generate_with_template(
            template_name="claim_decomposition",
            variables={"backstory": backstory_text},
            return_json=True
        )
        
        # Post-process claims
        claims = result.get("claims", [])
        dependencies = result.get("dependencies", [])
        
        # Assign UUIDs if not present
        for claim in claims:
            if "claim_id" not in claim or not claim["claim_id"]:
                claim["claim_id"] = f"claim_{uuid.uuid4().hex[:8]}"
        
        # Limit number of claims
        if len(claims) > self.max_claims:
            logger.warning(f"Too many claims ({len(claims)}), truncating to {self.max_claims}")
            claims = claims[:self.max_claims]
        
        logger.info(f"Decomposed into {len(claims)} atomic claims")
        
        return {
            "claims": claims,
            "dependencies": dependencies
        }
    
    def _format_backstory(self, backstory: Dict) -> str:
        """
        Formats backstory dictionary into readable text.
        
        Args:
            backstory: Backstory dictionary
            
        Returns:
            Formatted string
        """
        lines = []
        
        if "character_name" in backstory:
            lines.append(f"Character: {backstory['character_name']}")
        
        if "early_life" in backstory:
            lines.append(f"\nEarly Life:\n{backstory['early_life']}")
        
        if "formative_experiences" in backstory:
            lines.append(f"\nFormative Experiences:\n{backstory['formative_experiences']}")
        
        if "beliefs" in backstory and backstory["beliefs"]:
            lines.append(f"\nBeliefs:\n" + "\n".join(f"- {b}" for b in backstory["beliefs"]))
        
        if "fears" in backstory and backstory["fears"]:
            lines.append(f"\nFears:\n" + "\n".join(f"- {f}" for f in backstory["fears"]))
        
        if "ambitions" in backstory and backstory["ambitions"]:
            lines.append(f"\nAmbitions:\n" + "\n".join(f"- {a}" for a in backstory["ambitions"]))
        
        if "assumptions" in backstory and backstory["assumptions"]:
            lines.append(f"\nAssumptions about the world:\n" + "\n".join(f"- {a}" for a in backstory["assumptions"]))
        
        if "relationships" in backstory and backstory["relationships"]:
            lines.append(f"\nRelationships:")
            for person, relation in backstory["relationships"].items():
                lines.append(f"- {person}: {relation}")
        
        if "timeline" in backstory and backstory["timeline"]:
            lines.append(f"\nTimeline:")
            for event in backstory["timeline"]:
                age = event.get("age", "unknown")
                description = event.get("description", "")
                lines.append(f"- Age {age}: {description}")
        
        return "\n".join(lines)
    
    def categorize_claim(self, claim_text: str) -> str:
        """
        Categorizes a claim into a type.
        
        Args:
            claim_text: Text of the claim
            
        Returns:
            Category string
        """
        # Simple heuristic-based categorization
        text_lower = claim_text.lower()
        
        if any(word in text_lower for word in ["born", "grew up", "childhood", "family", "parents"]):
            return "early_life"
        elif any(word in text_lower for word in ["learned", "experienced", "happened", "event"]):
            return "formative_experience"
        elif any(word in text_lower for word in ["believes", "thinks", "assumes", "considers"]):
            return "belief"
        elif any(word in text_lower for word in ["fears", "afraid", "worried", "anxious"]):
            return "fear"
        elif any(word in text_lower for word in ["wants", "desires", "ambition", "goal", "aspires"]):
            return "ambition"
        elif any(word in text_lower for word in ["relationship", "friend", "enemy", "knows", "connected"]):
            return "relationship"
        elif any(word in text_lower for word in ["age", "years old", "when", "time"]):
            return "temporal"
        else:
            return "general"
    
    def extract_temporal_markers(self, claim_text: str) -> List[str]:
        """
        Extracts temporal markers from a claim.
        
        Args:
            claim_text: Text of the claim
            
        Returns:
            List of temporal markers
        """
        import re
        
        markers = []
        
        # Age patterns
        age_patterns = [
            r'age\s+(\d+)',
            r'(\d+)\s+years?\s+old',
            r'at\s+(\d+)',
        ]
        
        for pattern in age_patterns:
            matches = re.findall(pattern, claim_text, re.IGNORECASE)
            markers.extend(matches)
        
        # Time periods
        time_periods = [
            "childhood", "adolescence", "youth", "adulthood",
            "early life", "teenage years", "young adult"
        ]
        
        for period in time_periods:
            if period in claim_text.lower():
                markers.append(period)
        
        return markers
    
    def build_dependency_graph(self, claims: List[Dict]) -> Dict[str, List[str]]:
        """
        Builds a dependency graph between claims.
        
        Args:
            claims: List of claim dictionaries
            
        Returns:
            Dictionary mapping claim_id to list of dependent claim_ids
        """
        graph = {claim["claim_id"]: [] for claim in claims}
        
        # Simple heuristic: temporal claims may depend on other temporal claims
        # More sophisticated logic would use LLM
        
        for i, claim1 in enumerate(claims):
            markers1 = self.extract_temporal_markers(claim1["text"])
            
            for j, claim2 in enumerate(claims):
                if i != j:
                    markers2 = self.extract_temporal_markers(claim2["text"])
                    
                    # If claim2 happens before claim1, claim1 depends on claim2
                    # This is a simplified heuristic
                    if markers1 and markers2:
                        try:
                            age1 = int(markers1[0]) if markers1[0].isdigit() else float('inf')
                            age2 = int(markers2[0]) if markers2[0].isdigit() else float('inf')
                            
                            if age1 > age2 and age1 != float('inf') and age2 != float('inf'):
                                graph[claim1["claim_id"]].append(claim2["claim_id"])
                        except:
                            pass
        
        return graph
