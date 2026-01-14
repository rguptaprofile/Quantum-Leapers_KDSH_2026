"""
Main Reasoning Pipeline
Orchestrates the multi-stage consistency verification process
"""

from typing import Dict, List, Optional
from loguru import logger
import uuid
from datetime import datetime

from .claim_decomposer import ClaimDecomposer
from .evidence_extractor import EvidenceExtractor
from .consistency_checker import ConsistencyChecker
from .contradiction_detector import ContradictionDetector
from ..database.mongodb_client import MongoDBClient
from ..models.llm_interface import LLMInterface


class ReasoningPipeline:
    """
    Multi-stage pipeline for backstory consistency verification.
    
    Stages:
    1. Claim Decomposition - Break backstory into atomic claims
    2. Evidence Retrieval - Find relevant narrative evidence
    3. Consistency Check - Determine if claims are consistent
    4. Contradiction Detection - Identify contradictions
    5. Confidence Scoring - Calculate final judgment and confidence
    """
    
    def __init__(self, config: Dict):
        self.config = config
        
        # Initialize components
        self.claim_decomposer = ClaimDecomposer(config)
        self.evidence_extractor = EvidenceExtractor(config)
        self.consistency_checker = ConsistencyChecker(config)
        self.contradiction_detector = ContradictionDetector(config)
        self.llm = LLMInterface(config)
        self.db_client = MongoDBClient()
        
        self.enable_multi_stage = config.get("reasoning", {}).get("enable_multi_stage", True)
        
        logger.info("Initialized Reasoning Pipeline")
    
    def verify_backstory(
        self,
        novel_id: str,
        backstory: Dict,
        backstory_id: Optional[str] = None
    ) -> Dict:
        """
        Complete verification pipeline for a backstory.
        
        Args:
            novel_id: ID of the novel
            backstory: Backstory dictionary
            backstory_id: Optional backstory ID (generated if not provided)
            
        Returns:
            Complete analysis result with judgment and evidence
        """
        # Generate backstory ID if not provided
        if not backstory_id:
            backstory_id = f"backstory_{uuid.uuid4().hex[:12]}"
        
        logger.info(f"Starting verification for backstory: {backstory_id}")
        
        # Check cache
        cached = self.db_client.get_analysis(novel_id, backstory_id)
        if cached:
            logger.info("Found cached analysis")
            return cached
        
        # Store backstory
        backstory_doc = {
            "backstory_id": backstory_id,
            "novel_id": novel_id,
            "content": backstory
        }
        self.db_client.store_backstory(backstory_doc)
        
        # Stage 1: Claim Decomposition
        logger.info("Stage 1: Decomposing backstory into claims")
        decomposition = self.claim_decomposer.decompose(backstory)
        claims = decomposition["claims"]
        dependencies = decomposition.get("dependencies", [])
        
        if not claims:
            logger.warning("No claims extracted from backstory")
            return self._create_empty_result(novel_id, backstory_id)
        
        # Stage 2: Evidence Retrieval
        logger.info(f"Stage 2: Extracting evidence for {len(claims)} claims")
        evidence_items = self.evidence_extractor.extract_evidence_for_claims(
            claims=claims,
            novel_id=novel_id
        )
        
        # Create evidence-claim mapping
        evidence_by_claim = {}
        for evidence in evidence_items:
            claim_id = evidence["claim_id"]
            if claim_id not in evidence_by_claim:
                evidence_by_claim[claim_id] = []
            evidence_by_claim[claim_id].append(evidence)
        
        # Stage 3: Consistency Check
        logger.info("Stage 3: Checking consistency for each claim")
        claim_analyses = []
        for claim in claims:
            claim_evidence = evidence_by_claim.get(claim["claim_id"], [])
            analysis = self.consistency_checker.check_claim_consistency(
                claim=claim,
                evidence_items=claim_evidence
            )
            claim_analyses.append(analysis)
        
        # Aggregate consistency
        consistency_summary = self.consistency_checker.aggregate_consistency(claim_analyses)
        
        # Stage 4: Contradiction Detection
        logger.info("Stage 4: Detecting contradictions")
        contradictions = self.contradiction_detector.detect_contradictions(
            claim_analyses=claim_analyses,
            backstory=backstory,
            novel_id=novel_id
        )
        
        # Stage 5: Final Judgment
        logger.info("Stage 5: Computing final judgment")
        final_result = self._compute_final_judgment(
            claim_analyses=claim_analyses,
            consistency_summary=consistency_summary,
            contradictions=contradictions,
            novel_id=novel_id,
            backstory_id=backstory_id
        )
        
        # Create Evidence Dossier
        evidence_dossier = self._create_evidence_dossier(
            novel_id=novel_id,
            backstory_id=backstory_id,
            claims=claims,
            evidence_items=evidence_items,
            claim_analyses=claim_analyses
        )
        
        # Store evidence dossier
        dossier_id = self.db_client.store_evidence_dossier(evidence_dossier)
        final_result["evidence_dossier_id"] = dossier_id
        
        # Store analysis result
        self.db_client.store_analysis(final_result)
        
        logger.info(f"Verification complete: Label={final_result['label']}, Confidence={final_result['confidence']:.2f}")
        
        return final_result
    
    def _compute_final_judgment(
        self,
        claim_analyses: List[Dict],
        consistency_summary: Dict,
        contradictions: Dict,
        novel_id: str,
        backstory_id: str
    ) -> Dict:
        """
        Computes the final binary judgment with confidence.
        
        Args:
            claim_analyses: List of claim analyses
            consistency_summary: Aggregated consistency summary
            contradictions: Detected contradictions
            novel_id: Novel ID
            backstory_id: Backstory ID
            
        Returns:
            Final analysis result
        """
        total_claims = consistency_summary["total_claims"]
        consistent_claims = consistency_summary["consistent_claims"]
        contradicted_claims = consistency_summary["contradicted_claims"]
        
        # Decision logic
        label = 1  # Default: consistent
        confidence = 0.5
        rationale_parts = []
        
        # Check for critical contradictions
        critical_contradictions = contradictions.get("explicit_contradictions", [])
        critical_contradictions = [c for c in critical_contradictions if c["severity"] > 0.8]
        
        if critical_contradictions:
            label = 0
            confidence = max(c["severity"] for c in critical_contradictions)
            rationale_parts.append(
                f"Found {len(critical_contradictions)} critical explicit contradictions."
            )
        
        # Check contradiction ratio
        if total_claims > 0:
            contradict_ratio = contradicted_claims / total_claims
            
            if contradict_ratio > 0.5:
                label = 0
                confidence = min(0.95, 0.6 + contradict_ratio * 0.3)
                rationale_parts.append(
                    f"{contradicted_claims} out of {total_claims} claims ({contradict_ratio:.1%}) are contradicted."
                )
            elif contradict_ratio > 0.3:
                label = 0
                confidence = 0.6 + contradict_ratio * 0.2
                rationale_parts.append(
                    f"Significant contradictions found: {contradicted_claims}/{total_claims} claims."
                )
            else:
                # Mostly consistent
                consistent_ratio = consistent_claims / total_claims
                confidence = min(0.95, 0.5 + consistent_ratio * 0.4)
                rationale_parts.append(
                    f"{consistent_claims} out of {total_claims} claims ({consistent_ratio:.1%}) are consistent."
                )
        
        # Use LLM for final rationale if needed
        if not rationale_parts:
            rationale_parts.append("Analysis complete.")
        
        # Get detailed rationale from LLM
        detailed_rationale = self._generate_detailed_rationale(
            consistency_summary=consistency_summary,
            contradictions=contradictions,
            claim_analyses=claim_analyses,
            preliminary_label=label
        )
        
        # Build result
        result = {
            "novel_id": novel_id,
            "backstory_id": backstory_id,
            "label": label,
            "confidence": confidence,
            "rationale": detailed_rationale,
            "total_claims": total_claims,
            "consistent_claims": consistent_claims,
            "contradicted_claims": contradicted_claims,
            "ambiguous_claims": total_claims - consistent_claims - contradicted_claims,
            "claim_analyses": claim_analyses,
            "critical_contradictions": [c["claim_text"] for c in critical_contradictions],
            "strong_support": consistency_summary.get("strong_support", []),
            "created_at": datetime.utcnow()
        }
        
        return result
    
    def _generate_detailed_rationale(
        self,
        consistency_summary: Dict,
        contradictions: Dict,
        claim_analyses: List[Dict],
        preliminary_label: int
    ) -> str:
        """
        Generates detailed rationale using LLM.
        
        Args:
            consistency_summary: Consistency summary
            contradictions: Detected contradictions
            claim_analyses: List of claim analyses
            preliminary_label: Preliminary label (0 or 1)
            
        Returns:
            Detailed rationale string
        """
        try:
            # Format detailed results
            detailed_results = []
            for analysis in claim_analyses[:10]:  # Limit to top 10 for context length
                detailed_results.append(
                    f"- Claim: {analysis['claim_text']}\n"
                    f"  Consistent: {analysis['is_consistent']}\n"
                    f"  Confidence: {analysis['confidence']:.2f}\n"
                    f"  Reasoning: {analysis['reasoning'][:200]}..."
                )
            
            # Use LLM template
            result = self.llm.generate_with_template(
                template_name="final_judgment",
                variables={
                    "backstory": "(see detailed analysis)",
                    "novel_title": "Novel",
                    "total_claims": consistency_summary["total_claims"],
                    "consistent_claims": consistency_summary["consistent_claims"],
                    "contradicted_claims": consistency_summary["contradicted_claims"],
                    "ambiguous_claims": consistency_summary["ambiguous_claims"],
                    "detailed_results": "\n".join(detailed_results)
                },
                return_json=False
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating rationale: {e}")
            
            # Fallback
            return (
                f"Analysis of {consistency_summary['total_claims']} claims. "
                f"{consistency_summary['consistent_claims']} consistent, "
                f"{consistency_summary['contradicted_claims']} contradicted. "
                f"Final judgment: {'Consistent' if preliminary_label == 1 else 'Contradicted'}."
            )
    
    def _create_evidence_dossier(
        self,
        novel_id: str,
        backstory_id: str,
        claims: List[Dict],
        evidence_items: List[Dict],
        claim_analyses: List[Dict]
    ) -> Dict:
        """
        Creates a structured evidence dossier.
        
        Args:
            novel_id: Novel ID
            backstory_id: Backstory ID
            claims: List of claims
            evidence_items: List of evidence
            claim_analyses: List of claim analyses
            
        Returns:
            Evidence dossier document
        """
        # Map evidence to claims
        claim_evidence_map = {}
        for evidence in evidence_items:
            claim_id = evidence["claim_id"]
            if claim_id not in claim_evidence_map:
                claim_evidence_map[claim_id] = []
            claim_evidence_map[claim_id].append(evidence["evidence_id"])
        
        # Create dossier entries
        dossier_entries = []
        for claim in claims:
            claim_id = claim["claim_id"]
            claim_analysis = next((a for a in claim_analyses if a["claim_id"] == claim_id), None)
            
            if not claim_analysis:
                continue
            
            # Get evidence for this claim
            claim_evidence_ids = claim_evidence_map.get(claim_id, [])
            claim_evidence_items = [e for e in evidence_items if e["evidence_id"] in claim_evidence_ids]
            
            entry = {
                "claim": claim["text"],
                "claim_id": claim_id,
                "is_consistent": claim_analysis["is_consistent"],
                "evidence_excerpts": [e["excerpt"] for e in claim_evidence_items],
                "analysis": claim_analysis["reasoning"]
            }
            
            dossier_entries.append(entry)
        
        dossier = {
            "novel_id": novel_id,
            "backstory_id": backstory_id,
            "claims": claims,
            "evidence_items": evidence_items,
            "claim_evidence_map": claim_evidence_map,
            "dossier_entries": dossier_entries,
            "created_at": datetime.utcnow()
        }
        
        return dossier
    
    def _create_empty_result(self, novel_id: str, backstory_id: str) -> Dict:
        """
        Creates an empty result when no claims can be extracted.
        
        Args:
            novel_id: Novel ID
            backstory_id: Backstory ID
            
        Returns:
            Empty analysis result
        """
        return {
            "novel_id": novel_id,
            "backstory_id": backstory_id,
            "label": 1,  # Default to consistent if no claims
            "confidence": 0.5,
            "rationale": "No verifiable claims could be extracted from the backstory.",
            "total_claims": 0,
            "consistent_claims": 0,
            "contradicted_claims": 0,
            "ambiguous_claims": 0,
            "claim_analyses": [],
            "critical_contradictions": [],
            "strong_support": [],
            "created_at": datetime.utcnow()
        }
