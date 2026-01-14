# JanSeva AI - Quick Start Guide

## Setup Instructions

### 1. Install Dependencies

```powershell
# Navigate to project directory
cd "c:\Users\others\OneDrive\Desktop\Quantum Leapers_KDSH_2026\JanSeva AI"

# Create virtual environment
python -m venv venv

# Activate virtual environment (Windows)
.\venv\Scripts\activate

# Install requirements
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm
```

### 2. Configure Environment

```powershell
# Copy environment template
copy .env.example .env

# Edit .env file with your credentials
# Required:
# - OPENAI_API_KEY=your_api_key_here
# - MONGODB_URI=mongodb://localhost:27017/ (or your MongoDB Atlas URI)
```

### 3. Start MongoDB

#### Option A: Local MongoDB
```powershell
# Start MongoDB service
mongod --dbpath=./data/db
```

#### Option B: MongoDB Atlas (Cloud)
- Create account at https://www.mongodb.com/cloud/atlas
- Create a free cluster
- Get connection string and update MONGODB_URI in .env

### 4. Run System Check

```powershell
python run.py check
```

This will verify:
- OpenAI API key is set
- MongoDB connection works
- Required directories exist

### 5. Start the API Server

```powershell
python run.py api
```

The API will be available at: http://localhost:8000

## Usage Examples

### Example 1: Ingest a Novel

```powershell
# Using curl or PowerShell's Invoke-RestMethod
$body = @{
    novel_id = "the_lost_heir"
    novel_path = "data/sample_novels/the_lost_heir.txt"
    metadata = @{
        title = "The Lost Heir"
        author = "Sample Author"
    }
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/ingest" -Method Post -Body $body -ContentType "application/json"
```

### Example 2: Verify Backstory (Consistent)

```powershell
$backstory = @{
    novel_id = "the_lost_heir"
    backstory = @{
        character_name = "Jonathan Blake"
        early_life = "Jonathan was born in New York City in December 1985 to wealthy parents."
        formative_experiences = "His parents died when he was 15, and he moved to Boston."
        beliefs = @("Technology can help people", "Hard work pays off")
        ambitions = @("Start a company that helps underprivileged students")
    }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8000/verify" -Method Post -Body $backstory -ContentType "application/json"
```

### Example 3: Verify Backstory (Contradicted)

```powershell
$backstory = @{
    novel_id = "the_lost_heir"
    backstory = @{
        character_name = "Jonathan Blake"
        early_life = "Jonathan was born in Los Angeles in 1990."
        formative_experiences = "His parents divorced when he was 10."
        beliefs = @("Money is everything")
    }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8000/verify" -Method Post -Body $backstory -ContentType "application/json"
```

### Example 4: Get Analysis Results

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/analysis/the_lost_heir/backstory_123" -Method Get
```

### Example 5: Get Evidence Dossier

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/evidence/the_lost_heir/backstory_123" -Method Get
```

## API Documentation

Once the server is running, visit:
- **Interactive API Docs**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc

## Testing

```powershell
# Run tests
pytest tests/ -v

# Run with coverage
pytest --cov=src tests/
```

## Project Structure

```
JanSeva AI/
├── config/              # Configuration files
├── src/                 # Source code
│   ├── api/            # FastAPI application
│   ├── database/       # MongoDB client
│   ├── models/         # Embedding and LLM interfaces
│   ├── pathway_pipeline/ # Document processing
│   └── reasoning/      # Multi-stage reasoning
├── tests/              # Test suite
├── data/               # Data directory
│   ├── sample_novels/
│   └── sample_backstories/
├── logs/               # Application logs
├── requirements.txt    # Python dependencies
├── run.py             # Main execution script
└── README.md          # Documentation
```

## Troubleshooting

### MongoDB Connection Issues
```powershell
# Check if MongoDB is running
Get-Service MongoDB

# Or test connection manually
python -c "from pymongo import MongoClient; client = MongoClient('mongodb://localhost:27017/'); print(client.server_info())"
```

### OpenAI API Issues
```powershell
# Test API key
python -c "import openai; openai.api_key = 'your_key'; print(openai.Model.list())"
```

### Import Errors
```powershell
# Ensure virtual environment is activated
.\venv\Scripts\activate

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

## Key Features

### ✅ Track A Requirements
- **Pathway Integration**: Document ingestion and vector storage
- **MongoDB Integration**: Real-time data persistence
- **Novel NLP Methods**: Multi-stage reasoning, contrastive analysis
- **Long Context Handling**: Hierarchical chunking, context windows
- **Evidence Grounding**: Every claim backed by textual evidence

### ✅ Evaluation Criteria
- **Accuracy**: Multi-stage verification reduces errors
- **Novelty**: Custom claim decomposition, contrastive evidence analysis
- **Long Context**: Chapter detection, character state tracking, timeline verification
- **Not Template-Based**: Custom pipeline with selective LLM usage

## Next Steps

1. **Ingest your novels**: Use the `/ingest` endpoint
2. **Test backstories**: Use the `/verify` endpoint
3. **Review evidence**: Use the `/evidence` endpoint
4. **Monitor logs**: Check `logs/app.log` for detailed information
5. **Optimize**: Adjust configuration in `config/config.yaml`

## Support

For issues or questions:
- Check logs in `logs/` directory
- Review API documentation at `/docs`
- Examine configuration in `config/`

## Competition Submission

This project is designed for Track A submission with:
1. Complete working implementation
2. Pathway framework integration
3. MongoDB real-time capabilities
4. Novel reasoning approaches
5. Evidence-based judgments
6. Comprehensive documentation

Good luck with your submission! 🚀
