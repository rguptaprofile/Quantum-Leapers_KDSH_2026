# System Architecture

## Overview Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              USER INTERFACE                              │
│                         (REST API / Web Client)                          │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │
                                 │ HTTP/JSON
                                 │
┌────────────────────────────────▼────────────────────────────────────────┐
│                            FastAPI Server                                │
│                          (src/api/main.py)                               │
│                                                                           │
│  Endpoints:                                                               │
│    POST /verify      - Verify backstory consistency                      │
│    POST /ingest      - Ingest novel                                      │
│    GET  /analysis    - Get cached results                                │
│    GET  /evidence    - Get evidence dossier                              │
└────────┬─────────────────────────────────────────────────┬───────────────┘
         │                                                 │
         │                                                 │
         ▼                                                 ▼
┌────────────────────────────┐                 ┌──────────────────────────┐
│   Pathway Pipeline         │                 │  Reasoning Pipeline       │
│   (Document Processing)    │                 │  (Analysis Engine)        │
│                            │                 │                           │
│  ┌──────────────────────┐  │                 │  ┌────────────────────┐  │
│  │ Document Ingestion   │  │                 │  │ Claim Decomposer   │  │
│  │  - File reading      │  │                 │  │  - LLM-based       │  │
│  │  - Format parsing    │  │                 │  │  - Dependency graph│  │
│  │  - Metadata extract  │  │                 │  └────────────────────┘  │
│  └──────────────────────┘  │                 │            │              │
│            │                │                 │            ▼              │
│            ▼                │                 │  ┌────────────────────┐  │
│  ┌──────────────────────┐  │                 │  │ Evidence Extractor │  │
│  │ Chunking Strategy    │  │                 │  │  - Semantic search │  │
│  │  - Hierarchical      │  │                 │  │  - Multi-query     │  │
│  │  - Sentence-aware    │  │                 │  │  - Context expand  │  │
│  │  - Chapter detection │  │                 │  └────────────────────┘  │
│  └──────────────────────┘  │                 │            │              │
│            │                │                 │            ▼              │
│            ▼                │                 │  ┌────────────────────┐  │
│  ┌──────────────────────┐  │                 │  │ Consistency Checker│  │
│  │ Embedding Generation │  │                 │  │  - Evidence weight │  │
│  │  - SentenceTransform │  │                 │  │  - LLM analysis    │  │
│  │  - Batch processing  │  │                 │  │  - Confidence      │  │
│  └──────────────────────┘  │                 │  └────────────────────┘  │
│            │                │                 │            │              │
│            ▼                │                 │            ▼              │
│  ┌──────────────────────┐  │                 │  ┌────────────────────┐  │
│  │ Vector Store         │  │                 │  │Contradiction Detect│  │
│  │  - Semantic search   │  │                 │  │  - Timeline check  │  │
│  │  - Similarity match  │  │                 │  │  - Logic analysis  │  │
│  │  - Context retrieval │  │                 │  │  - Severity score  │  │
│  └──────────────────────┘  │                 │  └────────────────────┘  │
└────────────┬───────────────┘                 │            │              │
             │                                 │            ▼              │
             │                                 │  ┌────────────────────┐  │
             │                                 │  │  Final Judgment    │  │
             │                                 │  │  - Label (0/1)     │  │
             │                                 │  │  - Confidence      │  │
             │                                 │  │  - Rationale       │  │
             │                                 │  └────────────────────┘  │
             │                                 └──────────┬───────────────┘
             │                                            │
             │                                            │
             ▼                                            ▼
┌────────────────────────────────────────────────────────────────────────┐
│                            MongoDB Database                             │
│                                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
│  │   novels     │  │    chunks    │  │  backstories │  │  analyses  │ │
│  │              │  │              │  │              │  │            │ │
│  │  - novel_id  │  │  - chunk_id  │  │  - back_id   │  │  - label   │ │
│  │  - text      │  │  - text      │  │  - claims    │  │  - conf    │ │
│  │  - metadata  │  │  - embedding │  │  - content   │  │  - evidence│ │
│  │  - status    │  │  - metadata  │  │              │  │  - created │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └────────────┘ │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │                      evidence_dossiers                          │    │
│  │  - Claim-evidence linking                                       │    │
│  │  - Textual excerpts                                            │    │
│  │  - Analysis and reasoning                                       │    │
│  └────────────────────────────────────────────────────────────────┘    │
└────────────────────────────────────────────────────────────────────────┘
             │
             │
             ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         External Services                                │
│                                                                          │
│  ┌──────────────────────┐              ┌──────────────────────┐         │
│  │   OpenAI API         │              │   Sentence           │         │
│  │   (GPT-4)            │              │   Transformers       │         │
│  │                      │              │                      │         │
│  │  - LLM reasoning     │              │  - Embeddings        │         │
│  │  - JSON parsing      │              │  - Similarity        │         │
│  │  - Text generation   │              │  - Vector operations │         │
│  └──────────────────────┘              └──────────────────────┘         │
└────────────────────────────────────────────────────────────────────────┘
```

## Data Flow - Verification Process

```
1. USER REQUEST
   ↓
   POST /verify {novel_id, backstory}

2. CLAIM DECOMPOSITION
   ↓
   Backstory → [Claim 1, Claim 2, ..., Claim N]
   
   Example:
   "Lost parents at 15" → claim_001
   "Moved to Boston"     → claim_002

3. EVIDENCE RETRIEVAL (Per Claim)
   ↓
   claim_001 → Query Vector → MongoDB Vector Search
                ↓
   Retrieved Chunks: [chunk_45, chunk_67, chunk_89, ...]
   
   For each chunk:
     - LLM Analysis: Does this support/contradict?
     - Evidence Type: explicit_support | implicit_contradiction | etc.
     - Confidence: 0.85

4. CONSISTENCY CHECK (Per Claim)
   ↓
   Supporting Evidence:    [evidence_001, evidence_003]
   Contradicting Evidence: [evidence_007]
   ↓
   LLM Analysis → is_consistent: True/False
                  confidence: 0.78

5. CONTRADICTION DETECTION
   ↓
   Analyze all claim results:
   - Explicit contradictions
   - Timeline inconsistencies
   - Character trait conflicts
   ↓
   Critical contradictions: [claim_007]
   Severity scores: {claim_007: 0.95}

6. FINAL JUDGMENT
   ↓
   Inputs:
   - Consistent claims: 15/20
   - Contradicted claims: 5/20
   - Critical contradictions: 2
   
   Decision Logic:
   IF critical_contradictions > 0:
     label = 0
   ELSE IF contradicted_ratio > 0.5:
     label = 0
   ELSE:
     label = 1
   
   ↓
   
   OUTPUT: {
     label: 0 or 1,
     confidence: 0.85,
     rationale: "Detailed explanation...",
     evidence_dossier_id: "dossier_123"
   }
```

## Component Interactions

### Pathway Pipeline Components

```
┌───────────────────────────────────────────────────────┐
│              NovelIngestionPipeline                   │
│                                                        │
│  Input: Novel file path                               │
│    │                                                   │
│    ├──→ Read file                                     │
│    ├──→ HierarchicalChunker.chunk_text()             │
│    │      ├─ detect_chapters()                        │
│    │      ├─ split_into_sentences()                   │
│    │      └─ create_overlapping_chunks()              │
│    │                                                   │
│    ├──→ EmbeddingModel.encode_batch()                │
│    │                                                   │
│    └──→ MongoDB.store_chunks()                        │
│                                                        │
│  Output: Chunks stored with embeddings                │
└───────────────────────────────────────────────────────┘
```

### Reasoning Pipeline Components

```
┌───────────────────────────────────────────────────────┐
│              ReasoningPipeline                         │
│                                                        │
│  Input: novel_id, backstory                           │
│    │                                                   │
│    ├──→ ClaimDecomposer.decompose()                   │
│    │      └─ LLM: Break into atomic claims            │
│    │                                                   │
│    ├──→ For each claim:                               │
│    │    EvidenceExtractor.extract_evidence()          │
│    │      ├─ VectorStore.search()                     │
│    │      ├─ LLM: Analyze relevance                   │
│    │      └─ Return evidence items                    │
│    │                                                   │
│    ├──→ For each claim:                               │
│    │    ConsistencyChecker.check_consistency()        │
│    │      ├─ Separate supporting/contradicting        │
│    │      ├─ LLM: Analyze conflicts                   │
│    │      └─ Return is_consistent                     │
│    │                                                   │
│    ├──→ ContradictionDetector.detect()                │
│    │      ├─ Categorize contradictions                │
│    │      ├─ Assess severity                          │
│    │      └─ Check cross-claim conflicts              │
│    │                                                   │
│    └──→ Compute final judgment                        │
│          ├─ Apply decision logic                      │
│          ├─ Calculate confidence                      │
│          ├─ Generate rationale                        │
│          └─ Create evidence dossier                   │
│                                                        │
│  Output: {label, confidence, rationale, dossier}      │
└───────────────────────────────────────────────────────┘
```

## Technology Stack

```
┌─────────────────────────────────────────────────────┐
│                Application Layer                     │
│  - FastAPI (REST API)                               │
│  - Pydantic (Data validation)                       │
│  - Uvicorn (ASGI server)                           │
└─────────────────────────────────────────────────────┘
                         │
┌─────────────────────────────────────────────────────┐
│               Processing Layer                       │
│  - Pathway (Document streaming)                     │
│  - LangChain (LLM orchestration)                    │
│  - Sentence-Transformers (Embeddings)               │
│  - spaCy (NLP preprocessing)                        │
└─────────────────────────────────────────────────────┘
                         │
┌─────────────────────────────────────────────────────┐
│               Storage Layer                          │
│  - MongoDB (Document database)                      │
│  - PyMongo (Python driver)                          │
│  - Vector search (Embedded in MongoDB)              │
└─────────────────────────────────────────────────────┘
                         │
┌─────────────────────────────────────────────────────┐
│               External Services                      │
│  - OpenAI API (GPT-4)                              │
│  - Hugging Face Models (Embeddings)                │
└─────────────────────────────────────────────────────┘
```

## Deployment Architecture

```
┌─────────────────────────────────────────────────────┐
│              Production Setup                        │
│                                                      │
│  ┌──────────────┐      ┌──────────────┐            │
│  │  Load        │──────▶│  FastAPI     │            │
│  │  Balancer    │      │  Instances   │            │
│  │  (Nginx)     │      │  (Multiple)  │            │
│  └──────────────┘      └──────┬───────┘            │
│                               │                     │
│                               │                     │
│                        ┌──────▼───────┐            │
│                        │   MongoDB    │            │
│                        │   Cluster    │            │
│                        │  (Replica    │            │
│                        │   Set)       │            │
│                        └──────────────┘            │
│                                                      │
│  Environment: Docker containers                     │
│  Monitoring: Logs + Metrics                        │
│  Scaling: Horizontal (add more API instances)      │
└─────────────────────────────────────────────────────┘
```

This architecture ensures:
- ✅ Real-time processing with Pathway
- ✅ Persistent storage with MongoDB
- ✅ Scalable API with FastAPI
- ✅ Robust reasoning with multi-stage pipeline
- ✅ Evidence-grounded decisions
- ✅ Production-ready deployment
