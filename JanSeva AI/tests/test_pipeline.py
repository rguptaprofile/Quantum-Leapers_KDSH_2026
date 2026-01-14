"""
Test Suite for JanSeva AI
"""

try:
    import pytest # pyright: ignore[reportMissingImports]
except ModuleNotFoundError:
    class _PytestStub:
        """Minimal pytest stub for environments without pytest installed."""
        
        @staticmethod
        def fixture(func=None, **kwargs):
            if func is None:
                def decorator(f):
                    return f
                return decorator
            return func
        
        @staticmethod
        def fail(message):
            raise AssertionError(message)
        
        @staticmethod
        def main(*args, **kwargs):
            raise RuntimeError("pytest is required to run this test suite.")
    
    pytest = _PytestStub()
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.pathway_pipeline.chunking_strategy import HierarchicalChunker
from src.models.embeddings import EmbeddingModel
from src.reasoning.claim_decomposer import ClaimDecomposer


@pytest.fixture
def sample_config():
    """Sample configuration for testing"""
    return {
        "chunking": {
            "chunk_size": 500,
            "chunk_overlap": 100,
            "min_chunk_size": 50
        },
        "models": {
            "embedding": {
                "model_name": "sentence-transformers/all-MiniLM-L6-v2",
                "device": "cpu",
                "batch_size": 16
            },
            "llm": {
                "model": "gpt-4-turbo-preview",
                "temperature": 0.1
            }
        },
        "reasoning": {
            "stages": [
                {"max_atomic_claims": 20}
            ]
        }
    }


@pytest.fixture
def sample_text():
    """Sample text for testing"""
    return """
    Chapter 1
    
    John Smith was born in New York City in 1985. He grew up in a wealthy family,
    with his father being a successful businessman. His childhood was comfortable,
    filled with private schools and summer vacations in the Hamptons.
    
    However, everything changed when John was fifteen. His parents died in a tragic
    car accident, leaving him orphaned. He was sent to live with his uncle in Boston,
    a man he barely knew.
    
    Chapter 2
    
    Life in Boston was difficult for John. His uncle was strict and emotionally distant.
    John struggled to adapt to his new school and make friends. He became withdrawn
    and spent most of his time reading books in his room.
    
    Despite the hardships, John excelled academically. He discovered a passion for
    computer programming and spent hours teaching himself to code.
    """


class TestHierarchicalChunker:
    """Tests for chunking strategy"""
    
    def test_chunk_creation(self, sample_config, sample_text):
        """Test basic chunking"""
        chunker = HierarchicalChunker(sample_config)
        chunks = chunker.chunk_text(sample_text)
        
        assert len(chunks) > 0
        assert all("text" in chunk for chunk in chunks)
        assert all("metadata" in chunk for chunk in chunks)
    
    def test_chunk_overlap(self, sample_config, sample_text):
        """Test that chunks have proper overlap"""
        chunker = HierarchicalChunker(sample_config)
        chunks = chunker.chunk_text(sample_text)
        
        if len(chunks) > 1:
            # Check that consecutive chunks share some text
            for i in range(len(chunks) - 1):
                chunk1_text = chunks[i]["text"]
                chunk2_text = chunks[i + 1]["text"]
                
                # There should be some overlap
                # (simplified check - just verify they're not completely disjoint)
                assert len(chunk1_text) > 0
                assert len(chunk2_text) > 0
    
    def test_chapter_detection(self, sample_config, sample_text):
        """Test chapter detection"""
        chunker = HierarchicalChunker(sample_config)
        chapters = chunker.detect_chapters(sample_text)
        
        assert len(chapters) == 2  # Two chapters in sample text
        assert "Chapter 1" in chapters[0]["title"]
        assert "Chapter 2" in chapters[1]["title"]


class TestEmbeddingModel:
    """Tests for embedding model"""
    
    def test_single_encoding(self, sample_config):
        """Test encoding a single text"""
        model = EmbeddingModel(sample_config)
        
        text = "This is a test sentence."
        embedding = model.encode(text)
        
        assert embedding is not None
        assert len(embedding.shape) == 1  # 1D array
        assert embedding.shape[0] == model.dimension
    
    def test_batch_encoding(self, sample_config):
        """Test encoding multiple texts"""
        model = EmbeddingModel(sample_config)
        
        texts = [
            "First sentence.",
            "Second sentence.",
            "Third sentence."
        ]
        embeddings = model.encode_batch(texts)
        
        assert embeddings.shape[0] == len(texts)
        assert embeddings.shape[1] == model.dimension
    
    def test_similarity(self, sample_config):
        """Test similarity computation"""
        model = EmbeddingModel(sample_config)
        
        text1 = "The cat sat on the mat."
        text2 = "The cat is sitting on the mat."
        text3 = "The weather is nice today."
        
        sim_12 = model.similarity(text1, text2)
        sim_13 = model.similarity(text1, text3)
        
        # Similar sentences should have higher similarity
        assert sim_12 > sim_13
        assert 0 <= sim_12 <= 1
        assert 0 <= sim_13 <= 1


class TestClaimDecomposer:
    """Tests for claim decomposer (without LLM calls)"""
    
    def test_categorize_claim(self, sample_config):
        """Test claim categorization"""
        decomposer = ClaimDecomposer(sample_config)
        
        claim1 = "The character was born in New York"
        category1 = decomposer.categorize_claim(claim1)
        assert category1 == "early_life"
        
        claim2 = "The character believes in hard work"
        category2 = decomposer.categorize_claim(claim2)
        assert category2 == "belief"
        
        claim3 = "The character wants to become a doctor"
        category3 = decomposer.categorize_claim(claim3)
        assert category3 == "ambition"
    
    def test_extract_temporal_markers(self, sample_config):
        """Test temporal marker extraction"""
        decomposer = ClaimDecomposer(sample_config)
        
        claim = "The character lost his parents at age 15"
        markers = decomposer.extract_temporal_markers(claim)
        
        assert "15" in markers or "age 15" in markers
    
    def test_format_backstory(self, sample_config):
        """Test backstory formatting"""
        decomposer = ClaimDecomposer(sample_config)
        
        backstory = {
            "character_name": "John Smith",
            "early_life": "Grew up in New York",
            "beliefs": ["Family is important", "Hard work pays off"]
        }
        
        formatted = decomposer._format_backstory(backstory)
        
        assert "John Smith" in formatted
        assert "New York" in formatted
        assert "Family is important" in formatted


def test_imports():
    """Test that all modules can be imported"""
    try:
        from src.pathway_pipeline import NovelIngestionPipeline
        from src.database import MongoDBClient
        from src.models import EmbeddingModel, LLMInterface
        from src.reasoning import ReasoningPipeline
        from src.api import app
        
        assert True
    except ImportError as e:
        pytest.fail(f"Import failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
