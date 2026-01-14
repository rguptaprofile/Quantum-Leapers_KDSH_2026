# JanSeva AI: Backstory Consistency Verification System
## Track A: Systems Reasoning with NLP and Generative AI

A sophisticated real-time system that judges whether hypothetical character backstories are consistent with novel narratives using advanced NLP, Generative AI, and evidence-based reasoning.

## 🎯 Project Overview

This project implements a multi-stage reasoning pipeline that:
- **Ingests and processes full-length novels** using Pathway's streaming framework
- **Extracts evidence** from narrative text with semantic understanding
- **Links backstory claims** to textual evidence using multi-hop reasoning
- **Performs consistency analysis** with explainable AI techniques
- **Stores and retrieves** data in real-time using MongoDB

## 🏗️ Architecture

### Core Components

1. **Pathway Document Pipeline**
   - Real-time document ingestion from multiple sources
   - Intelligent chunking with context preservation
   - Vector indexing for semantic retrieval
   - Streaming updates and processing

2. **Evidence Extraction Engine**
   - Multi-level semantic search
   - Claim decomposition and analysis
   - Context-aware excerpt extraction
   - Temporal and causal reasoning

3. **Multi-Stage Reasoning Pipeline**
   - Stage 1: Claim Decomposition
   - Stage 2: Evidence Retrieval
   - Stage 3: Logical Consistency Check
   - Stage 4: Contradiction Detection
   - Stage 5: Confidence Scoring

4. **MongoDB Integration**
   - Novel storage and indexing
   - Backstory claim persistence
   - Evidence dossier caching
   - Analysis result versioning

## 🚀 Key Innovations (Track A Focus)

### 1. **Hierarchical Chunking with Context Windows**
- Overlapping semantic chunks preserve narrative flow
- Multi-scale retrieval (sentence, paragraph, chapter)
- Dynamic context expansion based on relevance

### 2. **Claim Decomposition & Verification**
- Breaks complex backstories into atomic claims
- Independent verification of each claim
- Logical dependency graph construction

### 3. **Contrastive Evidence Analysis**
- Finds both supporting AND contradicting evidence
- Weighted scoring based on evidence strength
- Handles implicit contradictions and world rules

### 4. **Selective Generation for Reasoning**
- LLM used for analysis, not end-to-end generation
- Custom scoring methods for evidence quality
- Step-by-step refinement with validation

### 5. **Long-Context Management**
- Maintains global narrative coherence
- Character state tracking across chapters
- Timeline consistency verification

## 📋 Technical Requirements Compliance

✅ **Pathway Integration**: Core document processing and retrieval  
✅ **NLP/GenAI**: Transformer embeddings + LLM reasoning  
✅ **Novel Approaches**: Multi-stage verification, contrastive analysis  
✅ **Long Context**: Hierarchical chunking, global coherence checks  
✅ **Evidence Grounding**: Every judgment backed by textual excerpts  

## 🛠️ Tech Stack

- **Pathway**: Document ingestion, vector store, streaming pipeline
- **MongoDB**: Persistent storage, real-time data access
- **LangChain**: LLM orchestration and prompt management
- **Sentence-Transformers**: Semantic embeddings
- **OpenAI GPT-4**: Reasoning and analysis
- **spaCy**: NLP preprocessing and entity recognition
- **FastAPI**: REST API for system access

## 📂 Project Structure

```
JanSeva AI/
├── config/
│   ├── config.yaml              # Main configuration
│   └── prompts.yaml             # LLM prompts
├── src/
│   ├── pathway_pipeline/
│   │   ├── document_ingestion.py
│   │   ├── chunking_strategy.py
│   │   └── vector_store.py
│   ├── database/
│   │   ├── mongodb_client.py
│   │   └── schema.py
│   ├── reasoning/
│   │   ├── claim_decomposer.py
│   │   ├── evidence_extractor.py
│   │   ├── consistency_checker.py
│   │   └── contradiction_detector.py
│   ├── models/
│   │   ├── embeddings.py
│   │   └── llm_interface.py
│   └── api/
│       ├── main.py
│       └── schemas.py
├── tests/
│   ├── test_pipeline.py
│   └── test_reasoning.py
├── data/
│   ├── sample_novels/
│   └── sample_backstories/
├── notebooks/
│   └── analysis.ipynb
├── requirements.txt
├── .env.example
└── run.py
```

## 🔧 Installation

### Prerequisites
- Python 3.10+
- MongoDB 6.0+
- OpenAI API Key

### Setup

```bash
# Clone the repository
cd "JanSeva AI"

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Setup environment variables
cp .env.example .env
# Edit .env with your API keys and MongoDB connection string
```

### MongoDB Setup

```bash
# Start MongoDB (if local)
mongod --dbpath=./data/db

# Or use MongoDB Atlas (cloud)
# Update MONGODB_URI in .env
```

## 🎮 Usage

### 1. Start the System

```bash
python run.py
```

### 2. Process a Novel

```python
from src.pathway_pipeline.document_ingestion import NovelIngestionPipeline

pipeline = NovelIngestionPipeline()
pipeline.ingest_novel("path/to/novel.txt", novel_id="novel_001")
```

### 3. Verify Backstory

```python
from src.api.main import verify_backstory

result = verify_backstory(
    novel_id="novel_001",
    backstory={
        "character": "John Doe",
        "early_life": "Grew up in a wealthy family...",
        "formative_experiences": "Lost his parents at age 10...",
        # ... more backstory details
    }
)

print(f"Consistency: {result['label']}")  # 0 or 1
print(f"Confidence: {result['confidence']}")
print(f"Evidence: {result['evidence_rationale']}")
```

### 4. API Usage

```bash
# Start API server
uvicorn src.api.main:app --reload

# POST request to verify backstory
curl -X POST "http://localhost:8000/verify" \
  -H "Content-Type: application/json" \
  -d '{
    "novel_id": "novel_001",
    "backstory": {...}
  }'
```

## 📊 Evaluation Metrics

The system tracks:
- **Accuracy**: Binary classification correctness
- **Precision/Recall**: For evidence extraction
- **F1 Score**: Overall performance
- **Evidence Quality**: Relevance and coverage
- **Inference Time**: End-to-end latency

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest --cov=src tests/

# Test specific module
pytest tests/test_reasoning.py
```

## 📈 Performance Optimizations

1. **Caching**: MongoDB caches embeddings and intermediate results
2. **Batch Processing**: Parallel evidence extraction
3. **Streaming**: Pathway enables real-time updates
4. **Indexing**: Vector and text indexes for fast retrieval

## 🎯 Evaluation Criteria Alignment

### Accuracy & Robustness
- Multi-stage verification reduces false positives
- Contrastive evidence analysis catches subtle contradictions
- Confidence scoring enables threshold tuning

### Novelty
- Claim decomposition with dependency graphs
- Hierarchical context-aware chunking
- Selective generation for reasoning (not end-to-end)
- Custom scoring combining semantic similarity + logical consistency

### Long Context Handling
- Global coherence tracking
- Character state evolution across narrative
- Timeline consistency verification
- Multi-scale retrieval (local + global context)

## 🔒 Data Privacy & Security

- Environment-based configuration
- Secure MongoDB connections
- API key encryption
- Audit logging for all operations

## 📝 License

MIT License

## 👥 Team

Quantum Leapers - KDSH 2026

## 🤝 Contributing

This is a competition submission. External contributions are not accepted during the competition period.

## 📧 Contact

For questions or issues, please contact the team through the competition platform.
