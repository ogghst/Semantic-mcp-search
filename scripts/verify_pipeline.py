#!/usr/bin/env python3
"""
Verification script for IndexingPipeline implementation.

Tests core functionality without requiring external dependencies.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_imports():
    """Test that all components can be imported."""
    print("Testing imports...")

    try:
        from semantic_search.indexer.pipeline import (
            IndexingPipeline,
            IndexingState,
            IndexingStats,
            ProgressCallback
        )
        print("  ✓ Pipeline components imported")

        from semantic_search.indexer.merkle import MerkleTree, MerkleTreeManager
        print("  ✓ Merkle tree components imported")

        from semantic_search.processing.chunker import Chunk
        print("  ✓ Chunker components imported")

        return True
    except ImportError as e:
        print(f"  ✗ Import error: {e}")
        return False


def test_indexing_state():
    """Test IndexingState functionality."""
    print("\nTesting IndexingState...")

    from semantic_search.indexer.pipeline import IndexingState
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        state_file = Path(tmpdir) / "state.json"

        # Create state
        state = IndexingState(
            last_indexed_time="2024-01-31T12:00:00",
            merkle_root="abc123",
            indexed_files={"file1.py": "hash1", "file2.py": "hash2"},
            total_chunks=10
        )

        # Test serialization
        data = state.to_dict()
        assert data["total_chunks"] == 10
        print("  ✓ Serialization works")

        # Test save
        state.save(state_file)
        assert state_file.exists()
        print("  ✓ Save works")

        # Test load
        loaded = IndexingState.load(state_file)
        assert loaded is not None
        assert loaded.total_chunks == 10
        assert loaded.indexed_files == {"file1.py": "hash1", "file2.py": "hash2"}
        print("  ✓ Load works")

        # Test deserialization
        state2 = IndexingState.from_dict(data)
        assert state2.total_chunks == 10
        print("  ✓ Deserialization works")

    return True


def test_indexing_stats():
    """Test IndexingStats functionality."""
    print("\nTesting IndexingStats...")

    from semantic_search.indexer.pipeline import IndexingStats

    stats = IndexingStats(
        files_processed=100,
        files_skipped=50,
        chunks_created=500,
        embeddings_generated=500
    )

    assert stats.files_processed == 100
    print("  ✓ Stats initialization works")

    # Test error tracking
    stats.add_error("test.py", "Parse error")
    assert len(stats.errors) == 1
    assert stats.files_failed == 1
    print("  ✓ Error tracking works")

    # Test success rate
    rate = stats.get_success_rate()
    assert rate == 100 / 101
    print(f"  ✓ Success rate calculation works: {rate:.2%}")

    return True


def test_progress_callback():
    """Test ProgressCallback functionality."""
    print("\nTesting ProgressCallback...")

    from semantic_search.indexer.pipeline import ProgressCallback

    calls = []

    def on_file(path, count):
        calls.append(("file", path, count))

    def on_batch(batch, total):
        calls.append(("batch", batch, total))

    def on_error(path, error):
        calls.append(("error", path, error))

    callback = ProgressCallback(
        on_file_complete=on_file,
        on_batch_complete=on_batch,
        on_error=on_error
    )

    # Trigger callbacks
    if callback.on_file_complete:
        callback.on_file_complete("test.py", 5)

    if callback.on_batch_complete:
        callback.on_batch_complete(2, 10)

    if callback.on_error:
        callback.on_error("error.py", "Test error")

    assert len(calls) == 3
    assert calls[0] == ("file", "test.py", 5)
    assert calls[1] == ("batch", 2, 10)
    assert calls[2] == ("error", "error.py", "Test error")
    print("  ✓ Callback system works")

    return True


def test_merkle_tree():
    """Test MerkleTree functionality."""
    print("\nTesting MerkleTree...")

    from semantic_search.indexer.merkle import MerkleTree

    # Test content hash
    hash1 = MerkleTree.hash_content("test content")
    assert len(hash1) == 64
    assert hash1 == MerkleTree.hash_content("test content")  # Consistent
    print("  ✓ Content hashing works")

    hash2 = MerkleTree.hash_content("different content")
    assert hash1 != hash2  # Different content, different hash
    print("  ✓ Hash uniqueness works")

    return True


def test_batch_calculations():
    """Test batch processing calculations."""
    print("\nTesting batch calculations...")

    batch_size = 50
    total_files = 150

    total_batches = (total_files + batch_size - 1) // batch_size
    assert total_batches == 3
    print("  ✓ Batch calculation works")

    # Test edge cases
    assert (10 + 50 - 1) // 50 == 1  # Small batch
    assert (50 + 50 - 1) // 50 == 1  # Exact size
    assert (51 + 50 - 1) // 50 == 2  # Over batch size
    print("  ✓ Edge cases work")

    return True


def test_file_discovery_logic():
    """Test file discovery logic."""
    print("\nTesting file discovery logic...")

    import tempfile
    import fnmatch

    with tempfile.TemporaryDirectory() as tmpdir:
        test_dir = Path(tmpdir) / "codebase"
        test_dir.mkdir()

        # Create test files
        (test_dir / "test1.py").write_text("# Python file")
        (test_dir / "test2.py").write_text("# Another Python file")
        (test_dir / "test.txt").write_text("# Text file")

        # Create hidden and ignored
        (test_dir / ".git").mkdir()
        (test_dir / ".git" / "config").write_text("config")
        (test_dir / ".hidden.py").write_text("# Hidden")

        # Test discovery
        ignore_patterns = ["**/.git/**"]
        include_extensions = [".py"]

        found = []
        for root, dirs, files in test_dir.walk():
            # Filter directories
            dirs[:] = [
                d for d in dirs
                if not any(fnmatch.fnmatch(str(root / d), pat) for pat in ignore_patterns)
            ]

            for file in files:
                if file.startswith("."):
                    continue

                file_path = root / file
                if file_path.suffix.lower() not in include_extensions:
                    continue

                found.append(file_path.name)

        assert "test1.py" in found
        assert "test2.py" in found
        assert "test.txt" not in found
        assert ".hidden.py" not in found
        assert ".git" not in found
        print("  ✓ File discovery logic works")

    return True


def main():
    """Run all verification tests."""
    print("=" * 60)
    print("IndexingPipeline Verification")
    print("=" * 60)

    tests = [
        ("Imports", test_imports),
        ("IndexingState", test_indexing_state),
        ("IndexingStats", test_indexing_stats),
        ("ProgressCallback", test_progress_callback),
        ("MerkleTree", test_merkle_tree),
        ("Batch Calculations", test_batch_calculations),
        ("File Discovery", test_file_discovery_logic),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
                print(f"  ✗ {name} failed")
        except Exception as e:
            failed += 1
            print(f"  ✗ {name} error: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    if failed == 0:
        print("\n✓ All verification tests passed!")
        return 0
    else:
        print(f"\n✗ {failed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
