"""
Comprehensive Integration Tests for Workflow 2: Semantic Indexing Pipeline.

This test suite validates the end-to-end integration of the semantic search
indexing pipeline including:
- Merkle tree diff detection for change tracking
- Code chunking with real Python/JavaScript files
- Vector store operations (add, search, delete)
- Embedding generation with both C2LLM and Remote providers
- Performance benchmarks for chunking and embedding generation

Test Coverage Target: >80%
"""

import time
import hashlib
from pathlib import Path
from typing import List, Dict, Any
import pytest
import numpy as np
from unittest.mock import Mock, AsyncMock, patch

from semantic_search.indexer.merkle import MerkleTree, MerkleNode
from semantic_search.storage.chromadb_store import ChromaDBStore
from semantic_search.storage.base import SearchResult
from semantic_search.embeddings.base import EmbeddingGenerator


# =============================================================================
# Test Class: Merkle Tree Diff Detection
# =============================================================================

class TestMerkleTreeDiffDetection:
    """
    Integration tests for Merkle tree-based change detection.

    Tests cover:
    - Building trees from file hashes
    - Detecting file additions, modifications, and deletions
    - Root hash verification
    - Serialization/deserialization
    """

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_build_merkle_tree_from_files(self, temp_code_directory: Path):
        """
        Test building a Merkle tree from a real code directory.

        Given:
            A directory with multiple Python files
        When:
            Building a Merkle tree from file hashes
        Then:
            Tree should have correct structure and root hash
        """
        # Generate file hashes
        file_hashes = {}
        for py_file in temp_code_directory.rglob("*.py"):
            content = py_file.read_text()
            file_hash = hashlib.sha256(content.encode()).hexdigest()
            file_hashes[py_file] = file_hash

        # Build tree
        tree = MerkleTree()
        root = tree.build(file_hashes)

        # Verify tree structure
        assert root is not None
        assert tree.get_root_hash() is not None
        assert len(tree.leaves) == len(file_hashes)

        # Verify all files are in leaves
        for file_path in file_hashes:
            assert file_path in tree.leaves
            assert tree.leaves[file_path].hash == file_hashes[file_path]

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_detect_file_changes(self, merkle_tree: MerkleTree):
        """
        Test detecting changes in files.

        Given:
            A Merkle tree built from file hashes
        When:
            Files are modified, added, or deleted
        Then:
            get_changed_files should return correct diff
        """
        # Original files
        original_hashes = {
            Path("/src/module1.py"): "a1b2c3d4e5f6",
            Path("/src/module2.py"): "b2c3d4e5f6a1",
        }

        # Modified file
        new_hashes = {
            Path("/src/module1.py"): "modified_hash_xyz",
            Path("/src/module2.py"): "b2c3d4e5f6a1",  # Unchanged
        }

        changed = merkle_tree.get_changed_files(new_hashes)

        # Should detect modified file
        assert Path("/src/module1.py") in changed
        # Unchanged file should not be in changed list
        assert Path("/src/module2.py") not in changed

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_detect_added_files(self, merkle_tree: MerkleTree):
        """
        Test detecting new files added to the tree.

        Given:
            A Merkle tree with existing files
        When:
            New files are added
        Then:
            get_changed_files should identify new files
        """
        # Add new file
        new_hashes = {
            Path("/src/module1.py"): "a1b2c3d4e5f6",
            Path("/src/module2.py"): "b2c3d4e5f6a1",
            Path("/src/utils/helper.py"): "c3d4e5f6a1b2",
            Path("/tests/test_module.py"): "d4e5f6a1b2c3",
            Path("/src/new_module.py"): "new_file_hash",  # New file
        }

        changed = merkle_tree.get_changed_files(new_hashes)

        assert Path("/src/new_module.py") in changed

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_detect_deleted_files(self, merkle_tree: MerkleTree):
        """
        Test detecting deleted files from the tree.

        Given:
            A Merkle tree with existing files
        When:
            Files are removed
        Then:
            get_changed_files should identify deleted files
        """
        # Remove one file
        new_hashes = {
            Path("/src/module1.py"): "a1b2c3d4e5f6",
            Path("/src/module2.py"): "b2c3d4e5f6a1",
            Path("/tests/test_module.py"): "d4e5f6a1b2c3",
            # /src/utils/helper.py is deleted
        }

        changed = merkle_tree.get_changed_files(new_hashes)

        assert Path("/src/utils/helper.py") in changed

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_merkle_tree_serialization(self, merkle_tree: MerkleTree):
        """
        Test serializing and deserializing Merkle tree.

        Given:
            A built Merkle tree
        When:
            Serializing to dict and deserializing back
        Then:
            Tree structure should be preserved
        """
        # Serialize
        tree_dict = merkle_tree.to_dict()

        assert "root" in tree_dict
        assert "files" in tree_dict
        assert len(tree_dict["files"]) == 4

        # Deserialize
        restored_tree = MerkleTree.from_dict(tree_dict)

        # Verify root hash matches
        assert restored_tree.get_root_hash() == merkle_tree.get_root_hash()

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_verify_file_integrity(self, merkle_tree: MerkleTree):
        """
        Test verifying file content integrity.

        Given:
            A Merkle tree with file hashes
        When:
            Verifying file content hash
        Then:
            Should return True for matching hash, False otherwise
        """
        file_path = Path("/src/module1.py")
        correct_hash = "a1b2c3d4e5f6"
        incorrect_hash = "wrong_hash"

        # Correct hash should verify
        assert merkle_tree.verify_file(file_path, correct_hash) is True

        # Incorrect hash should fail
        assert merkle_tree.verify_file(file_path, incorrect_hash) is False

        # Non-existent file should fail
        assert merkle_tree.verify_file(Path("/nonexistent.py"), "hash") is False


# =============================================================================
# Test Class: End-to-End Code Chunking
# =============================================================================

class TestCodeChunkingIntegration:
    """
    Integration tests for code chunking functionality.

    Tests cover:
    - Chunking real Python files
    - Chunking JavaScript files
    - Token count estimation
    - Metadata extraction
    - Chunk size and overlap handling
    """

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_python_file(self, sample_python_file: Path):
        """
        Test chunking a real Python file.

        Given:
            A Python file with classes and functions
        When:
            Chunking the file
        Then:
            Should produce semantic chunks with metadata
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=500,
            overlap=50
        )

        # Verify chunks were created
        assert len(chunks) > 0

        # Verify chunk structure (Chunk dataclass)
        for chunk in chunks:
            assert hasattr(chunk, "content")
            assert hasattr(chunk, "start_line")
            assert hasattr(chunk, "end_line")
            assert hasattr(chunk, "file_path")
            assert hasattr(chunk, "node_type")
            assert hasattr(chunk, "metadata")
            assert chunk.metadata.get("language") == "python"

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_javascript_file(self, sample_javascript_file: Path):
        """
        Test chunking a JavaScript file.

        Given:
            A JavaScript file with classes and functions
        When:
            Chunking the file
        Then:
            Should produce semantic chunks with correct language
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        chunks = chunker.chunk_file(
            file_path=sample_javascript_file,
            chunk_size=500,
            overlap=50
        )

        # Verify chunks were created
        assert len(chunks) > 0

        # Verify language detection
        for chunk in chunks:
            assert chunk.metadata.get("language") in ["javascript", "js"]

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_respects_boundaries(self, sample_python_file: Path):
        """
        Test that chunking respects function/class boundaries.

        Given:
            A Python file with multiple definitions
        When:
            Chunking the file
        Then:
            Chunks should align with semantic boundaries
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=300,
            overlap=30
        )

        # Verify chunks don't split in middle of lines (rough check)
        for chunk in chunks:
            lines = chunk.content.split("\n")
            # First and last lines should be complete
            assert len(lines[0].strip()) > 0
            assert len(lines[-1].strip()) > 0

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_metadata_extraction(self, sample_python_file: Path):
        """
        Test extraction of metadata from chunks.

        Given:
            A Python file with named functions/classes
        When:
            Chunking the file
        Then:
            Metadata should include function/class names
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=500,
            overlap=50
        )

        # Check for metadata
        for chunk in chunks:
            assert hasattr(chunk, "metadata")
            assert isinstance(chunk.metadata, dict)

            # If chunk has metadata type, verify it
            if "type" in chunk.metadata:
                assert chunk.metadata["type"] in ["function", "class", "module", "size_chunk"]

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_with_different_sizes(self, sample_python_file: Path):
        """
        Test chunking with different chunk sizes.

        Given:
            A Python file
        When:
            Chunking with different sizes
        Then:
            Should produce different number of chunks
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        # Small chunks
        small_chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=100,
            overlap=10
        )

        # Large chunks
        large_chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=1000,
            overlap=100
        )

        # Small chunks should be more numerous
        assert len(small_chunks) >= len(large_chunks)


# =============================================================================
# Test Class: Vector Store Operations
# =============================================================================

class TestVectorStoreOperations:
    """
    Integration tests for vector store operations.

    Tests cover:
    - Adding embeddings
    - Batch adding embeddings
    - Searching with similarity
    - Deleting embeddings
    - Metadata filtering
    """

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_add_single_embedding(self, chromadb_store: ChromaDBStore):
        """
        Test adding a single embedding to the store.

        Given:
            A ChromaDB store
        When:
            Adding an embedding with metadata
        Then:
            Embedding should be stored and retrievable
        """
        # Create test embedding
        embedding = np.random.rand(1536).tolist()
        metadata = {
            "file_path": "/src/test.py",
            "function": "test_function",
            "start_line": 10,
            "end_line": 20
        }
        content = "def test_function():\n    pass"

        # Add embedding
        await chromadb_store.add(
            id="test_id_1",
            embedding=embedding,
            metadata=metadata,
            content=content
        )

        # Verify count
        count = await chromadb_store.count()
        assert count == 1

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_add_batch_embeddings(self, chromadb_store: ChromaDBStore):
        """
        Test batch adding embeddings.

        Given:
            A ChromaDB store
        When:
            Adding multiple embeddings in batch
        Then:
            All embeddings should be stored
        """
        # Create batch of embeddings
        ids = [f"test_id_{i}" for i in range(10)]
        embeddings = [np.random.rand(1536).tolist() for _ in range(10)]
        metadatas = [
            {
                "file_path": f"/src/file_{i}.py",
                "index": i
            }
            for i in range(10)
        ]
        contents = [f"def function_{i}():\n    pass" for i in range(10)]

        # Add batch
        await chromadb_store.add_batch(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            contents=contents
        )

        # Verify count
        count = await chromadb_store.count()
        assert count == 10

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_search_embeddings(self, chromadb_store: ChromaDBStore):
        """
        Test searching for similar embeddings.

        Given:
            A store with embeddings
        When:
            Searching with a query embedding
        Then:
            Should return similar results with scores
        """
        # Add some embeddings
        ids = [f"test_id_{i}" for i in range(5)]
        embeddings = [np.random.rand(1536).tolist() for _ in range(5)]
        metadatas = [{"file_path": f"/src/file_{i}.py"} for i in range(5)]
        contents = [f"content_{i}" for i in range(5)]

        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)

        # Search
        query_embedding = np.random.rand(1536).tolist()
        results = await chromadb_store.search(
            query_embedding=query_embedding,
            limit=3
        )

        # Verify results
        assert len(results) <= 3
        for result in results:
            assert isinstance(result, SearchResult)
            assert result.id in ids
            assert 0 <= result.score <= 1

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_search_with_filters(self, chromadb_store: ChromaDBStore):
        """
        Test searching with metadata filters.

        Given:
            A store with embeddings with different metadata
        When:
            Searching with specific filters
        Then:
            Should only return matching embeddings
        """
        # Add embeddings with different file paths
        ids = ["file1", "file2", "file3"]
        embeddings = [np.random.rand(1536).tolist() for _ in range(3)]
        metadatas = [
            {"file_path": "/src/module1.py", "type": "function"},
            {"file_path": "/src/module2.py", "type": "class"},
            {"file_path": "/tests/test.py", "type": "test"},
        ]
        contents = ["content1", "content2", "content3"]

        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)

        # Search with filter
        query_embedding = np.random.rand(1536).tolist()
        results = await chromadb_store.search(
            query_embedding=query_embedding,
            limit=10,
            filters={"type": "function"}
        )

        # Should only return function type
        for result in results:
            assert result.metadata.get("type") == "function"

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_delete_embedding(self, chromadb_store: ChromaDBStore):
        """
        Test deleting an embedding.

        Given:
            A store with embeddings
        When:
            Deleting an embedding by ID
        Then:
            Embedding should be removed
        """
        # Add embedding
        embedding = np.random.rand(1536).tolist()
        await chromadb_store.add(
            id="to_delete",
            embedding=embedding,
            metadata={"test": "data"},
            content="test content"
        )

        # Verify it exists
        assert await chromadb_store.count() == 1

        # Delete
        await chromadb_store.delete("to_delete")

        # Verify deleted
        assert await chromadb_store.count() == 0

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_delete_by_metadata(self, chromadb_store: ChromaDBStore):
        """
        Test deleting embeddings by metadata.

        Given:
            A store with embeddings with different metadata
        When:
            Deleting by metadata filter
        Then:
            Matching embeddings should be removed
        """
        # Add embeddings
        ids = ["test1", "test2", "test3"]
        embeddings = [np.random.rand(1536).tolist() for _ in range(3)]
        metadatas = [
            {"type": "function", "file": "a"},
            {"type": "class", "file": "b"},
            {"type": "function", "file": "c"},
        ]
        contents = ["a", "b", "c"]

        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)

        # Delete all functions
        await chromadb_store.delete_by_metadata({"type": "function"})

        # Should have 1 remaining (the class)
        assert await chromadb_store.count() == 1

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_get_embedding(self, chromadb_store: ChromaDBStore):
        """
        Test retrieving an embedding by ID.

        Given:
            A store with embeddings
        When:
            Getting an embedding by ID
        Then:
            Should return the correct embedding
        """
        # Add embedding
        embedding = np.random.rand(1536).tolist()
        metadata = {"file": "/test.py", "line": 42}
        content = "test content"

        await chromadb_store.add(
            id="get_test",
            embedding=embedding,
            metadata=metadata,
            content=content
        )

        # Get embedding
        result = await chromadb_store.get("get_test")

        assert result is not None
        assert result.id == "get_test"
        assert result.content == content
        assert result.metadata == {"file": "/test.py", "line": 42}

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_clear_store(self, chromadb_store: ChromaDBStore):
        """
        Test clearing all embeddings.

        Given:
            A store with multiple embeddings
        When:
            Clearing the store
        Then:
            All embeddings should be removed
        """
        # Add embeddings
        for i in range(5):
            await chromadb_store.add(
                id=f"test_{i}",
                embedding=np.random.rand(1536).tolist(),
                metadata={"index": i},
                content=f"content_{i}"
            )

        # Verify count
        assert await chromadb_store.count() == 5

        # Clear
        await chromadb_store.clear()

        # Verify empty
        assert await chromadb_store.count() == 0


# =============================================================================
# Test Class: Embedding Generation
# =============================================================================

class TestEmbeddingGeneration:
    """
    Integration tests for embedding generation.

    Tests cover:
    - C2LLM provider embeddings
    - Remote provider embeddings
    - Batch embedding generation
    - Normalization
    - Dimension consistency
    """

    @pytest.mark.integration
    @pytest.mark.embedding
    @pytest.mark.asyncio
    async def test_c2llm_single_embedding(self, c2llm_provider: Mock):
        """
        Test generating single embedding with C2LLM.

        Given:
            A C2LLM embedding provider
        When:
            Generating embedding for text
        Then:
            Should return embedding with correct dimension
        """
        text = "def hello_world():\n    print('Hello, World!')"

        embedding = await c2llm_provider.embed(text)

        # Verify dimension
        assert len(embedding) == 768  # CodeBERT dimension

        # Verify all values are floats
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.integration
    @pytest.mark.embedding
    @pytest.mark.asyncio
    async def test_c2llm_batch_embeddings(self, c2llm_provider: Mock):
        """
        Test generating batch embeddings with C2LLM.

        Given:
            A C2LLM embedding provider
        When:
            Generating embeddings for multiple texts
        Then:
            Should return list of embeddings with same dimension
        """
        texts = [
            "function test1() { return true; }",
            "class MyClass { constructor() {} }",
            "import numpy as np"
        ]

        embeddings = await c2llm_provider.embed_batch(texts)

        # Verify count
        assert len(embeddings) == len(texts)

        # Verify dimensions
        for emb in embeddings:
            assert len(emb) == 768

    @pytest.mark.integration
    @pytest.mark.embedding
    @pytest.mark.asyncio
    async def test_remote_embedding(self, mock_embedding_provider: Mock):
        """
        Test generating embedding with remote provider.

        Given:
            A remote embedding provider
        When:
            Generating embedding for text
        Then:
            Should return normalized embedding
        """
        text = "def test_function():\n    pass"

        embedding = await mock_embedding_provider.embed_documents([text])[0]

        # Verify embedding is list of floats
        assert isinstance(embedding, list)
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.integration
    @pytest.mark.embedding
    def test_embedding_normalization(self):
        """
        Test L2 normalization of embeddings.

        Given:
            An embedding vector
        When:
            Normalizing with L2 norm
        Then:
            Result should have unit norm
        """
        from semantic_search.embeddings.base import EmbeddingGenerator

        # Create non-normalized embedding
        embedding = [1.0, 2.0, 3.0, 4.0]

        # Normalize
        normalized = EmbeddingGenerator.normalize(embedding)

        # Calculate norm
        norm = np.linalg.norm(np.array(normalized))

        # Should be approximately 1.0
        assert abs(norm - 1.0) < 1e-6

    @pytest.mark.integration
    @pytest.mark.embedding
    def test_cosine_similarity(self):
        """
        Test cosine similarity calculation.

        Given:
            Two embedding vectors
        When:
            Calculating cosine similarity
        Then:
            Should return similarity between -1 and 1
        """
        from semantic_search.embeddings.base import EmbeddingGenerator

        # Identical vectors
        emb1 = [1.0, 2.0, 3.0]
        emb2 = [1.0, 2.0, 3.0]

        similarity = EmbeddingGenerator.cosine_similarity(emb1, emb2)
        assert abs(similarity - 1.0) < 1e-6

        # Orthogonal vectors
        emb3 = [1.0, 0.0, 0.0]
        emb4 = [0.0, 1.0, 0.0]

        similarity = EmbeddingGenerator.cosine_similarity(emb3, emb4)
        assert abs(similarity - 0.0) < 1e-6

    @pytest.mark.integration
    @pytest.mark.embedding
    @pytest.mark.asyncio
    async def test_embedding_determinism(self, c2llm_provider: Mock):
        """
        Test that embeddings are deterministic.

        Given:
            Same input text
        When:
            Generating embeddings multiple times
        Then:
            Should produce identical embeddings
        """
        text = "def test():\n    pass"

        # Generate twice
        emb1 = await c2llm_provider.embed(text)
        emb2 = await c2llm_provider.embed(text)

        # Should be identical
        assert len(emb1) == len(emb2)
        # Note: Mock uses hash-based seed, so should be deterministic
        for i in range(len(emb1)):
            assert abs(emb1[i] - emb2[i]) < 1e-6


# =============================================================================
# Test Class: Performance Benchmarks
# =============================================================================

class TestPerformanceBenchmarks:
    """
    Performance benchmark tests for indexing operations.

    Tests cover:
    - Chunking performance
    - Embedding generation performance
    - Vector store operation performance
    - End-to-end indexing pipeline performance
    """

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    def test_chunking_performance(self, sample_python_file: Path):
        """
        Benchmark chunking performance.

        Given:
            A Python file
        When:
            Chunking with different sizes
        Then:
            Should complete within performance threshold
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        # Measure chunking time
        start_time = time.time()
        chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=500,
            overlap=50
        )
        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: should chunk in <100ms for typical file
        assert duration_ms < 100, f"Chunking took {duration_ms:.2f}ms, expected <100ms"

        # Also verify chunks were produced
        assert len(chunks) > 0

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_embedding_generation_performance(self, c2llm_provider: Mock):
        """
        Benchmark embedding generation performance.

        Given:
            A list of code snippets
        When:
            Generating embeddings
        Then:
            Should complete within performance threshold
        """
        texts = [
            "def function_{i}():\n    pass".format(i=i)
            for i in range(50)
        ]

        # Measure embedding time
        start_time = time.time()
        embeddings = await c2llm_provider.embed_batch(texts)
        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: should embed 50 texts in <5s (mock will be fast)
        assert duration_ms < 5000, f"Embedding took {duration_ms:.2f}ms, expected <5000ms"

        # Verify all embeddings generated
        assert len(embeddings) == len(texts)

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_vector_store_batch_add_performance(self, chromadb_store: ChromaDBStore):
        """
        Benchmark batch add to vector store.

        Given:
            A batch of embeddings
        When:
            Adding to vector store
        Then:
            Should complete within reasonable time
        """
        # Create batch of 100 embeddings
        batch_size = 100
        ids = [f"perf_test_{i}" for i in range(batch_size)]
        embeddings = [np.random.rand(1536).tolist() for _ in range(batch_size)]
        metadatas = [{"index": i} for i in range(batch_size)]
        contents = [f"content_{i}" for i in range(batch_size)]

        # Measure add time
        start_time = time.time()
        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)
        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: should add 100 embeddings in <2s
        assert duration_ms < 2000, f"Batch add took {duration_ms:.2f}ms, expected <2000ms"

        # Verify all added
        count = await chromadb_store.count()
        assert count == batch_size

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_search_performance(self, chromadb_store: ChromaDBStore):
        """
        Benchmark search performance.

        Given:
            A vector store with many embeddings
        When:
            Performing similarity search
        Then:
            Should return results quickly
        """
        # Add 100 embeddings
        batch_size = 100
        ids = [f"search_test_{i}" for i in range(batch_size)]
        embeddings = [np.random.rand(1536).tolist() for _ in range(batch_size)]
        metadatas = [{"index": i} for i in range(batch_size)]
        contents = [f"content_{i}" for i in range(batch_size)]

        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)

        # Measure search time
        query_embedding = np.random.rand(1536).tolist()

        start_time = time.time()
        results = await chromadb_store.search(
            query_embedding=query_embedding,
            limit=10
        )
        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: search should be <500ms
        assert duration_ms < 500, f"Search took {duration_ms:.2f}ms, expected <500ms"

        # Verify results
        assert len(results) <= 10

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_end_to_end_indexing_performance(
        self,
        sample_python_file: Path,
        chromadb_store: ChromaDBStore,
        c2llm_provider: Mock
    ):
        """
        Benchmark end-to-end indexing pipeline.

        Given:
            A code file
        When:
            Running full indexing pipeline (chunk -> embed -> store)
        Then:
            Should complete within performance threshold
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        # Measure full pipeline
        start_time = time.time()

        # Step 1: Chunk
        chunker = TreeSitterChunker()
        chunks = chunker.chunk_file(
            file_path=sample_python_file,
            chunk_size=500,
            overlap=50
        )

        # Step 2: Embed
        texts = [chunk.content for chunk in chunks]
        embeddings = await c2llm_provider.embed_batch(texts)

        # Step 3: Store
        ids = [f"{sample_python_file.stem}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "file_path": str(sample_python_file),
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "language": chunk.metadata.get("language", "unknown")
            }
            for chunk in chunks
        ]
        contents = texts

        await chromadb_store.add_batch(ids, embeddings, metadatas, contents)

        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: full pipeline should be <1s for small file
        assert duration_ms < 1000, f"Full pipeline took {duration_ms:.2f}ms, expected <1000ms"

        # Verify stored
        count = await chromadb_store.count()
        assert count == len(chunks)

    @pytest.mark.integration
    @pytest.mark.performance
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_merkle_tree_build_performance(self, temp_code_directory: Path):
        """
        Benchmark Merkle tree building performance.

        Given:
            A directory with multiple files
        When:
            Building Merkle tree
        Then:
            Should complete quickly
        """
        # Generate file hashes
        file_hashes = {}
        for py_file in temp_code_directory.rglob("*.py"):
            content = py_file.read_text()
            file_hash = hashlib.sha256(content.encode()).hexdigest()
            file_hashes[py_file] = file_hash

        # Measure build time
        start_time = time.time()
        tree = MerkleTree()
        tree.build(file_hashes)
        duration_ms = (time.time() - start_time) * 1000

        # Performance assertion: should build in <50ms for small directory
        assert duration_ms < 50, f"Merkle tree build took {duration_ms:.2f}ms, expected <50ms"

        # Verify tree built
        assert tree.get_root_hash() is not None


# =============================================================================
# Test Class: Edge Cases and Error Handling
# =============================================================================

class TestEdgeCases:
    """
    Tests for edge cases and error handling.

    Tests cover:
    - Empty inputs
    - Large files
    - Special characters
    - Concurrent operations
    """

    @pytest.mark.integration
    @pytest.mark.indexing
    def test_merkle_tree_empty_files(self):
        """
        Test building Merkle tree with no files.

        Given:
            Empty file hash dictionary
        When:
            Building tree
        Then:
            Should handle gracefully
        """
        tree = MerkleTree()
        root = tree.build({})

        assert root is None
        assert tree.get_root_hash() is None

    @pytest.mark.integration
    @pytest.mark.chunking
    def test_chunk_empty_file(self, tmp_path: Path):
        """
        Test chunking an empty file.

        Given:
            An empty file
        When:
            Chunking the file
        Then:
            Should handle gracefully
        """
        from semantic_search.processing.chunker import TreeSitterChunker

        empty_file = tmp_path / "empty.py"
        empty_file.write_text("")

        chunker = TreeSitterChunker()
        chunks = chunker.chunk_file(
            file_path=empty_file,
            chunk_size=500,
            overlap=50
        )

        # Should return empty list or handle gracefully
        assert isinstance(chunks, list)

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_search_empty_store(self, chromadb_store: ChromaDBStore):
        """
        Test searching empty vector store.

        Given:
            An empty vector store
        When:
            Performing search
        Then:
            Should return empty results
        """
        query_embedding = np.random.rand(1536).tolist()
        results = await chromadb_store.search(query_embedding, limit=10)

        assert len(results) == 0

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_get_nonexistent_embedding(self, chromadb_store: ChromaDBStore):
        """
        Test getting non-existent embedding.

        Given:
            A vector store
        When:
            Getting non-existent ID
        Then:
            Should return None
        """
        result = await chromadb_store.get("nonexistent_id")

        assert result is None

    @pytest.mark.integration
    @pytest.mark.vector_store
    @pytest.mark.asyncio
    async def test_concurrent_add_operations(self, chromadb_store: ChromaDBStore):
        """
        Test concurrent add operations.

        Given:
            A vector store
        When:
            Multiple concurrent add operations
        Then:
            Should handle without errors
        """
        import asyncio

        # Create concurrent add tasks
        tasks = []
        for i in range(10):
            task = chromadb_store.add(
                id=f"concurrent_{i}",
                embedding=np.random.rand(1536).tolist(),
                metadata={"index": i},
                content=f"content_{i}"
            )
            tasks.append(task)

        # Execute concurrently
        await asyncio.gather(*tasks)

        # Verify all added
        count = await chromadb_store.count()
        assert count == 10
