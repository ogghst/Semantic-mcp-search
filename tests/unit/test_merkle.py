"""
Unit tests for the MerkleTree indexer.

Comprehensive tests for Merkle tree-based change detection including:
- Tree construction from files
- Content-based hashing
- Change detection (add, modify, remove)
- Persistence (save/load)
- Edge cases and error handling
"""

import json
import hashlib
from pathlib import Path
from typing import Dict

import pytest

from src.semantic_search.indexer.merkle import MerkleNode, MerkleTree, MerkleTreeManager


class TestMerkleNode:
    """Test cases for MerkleNode."""

    def test_leaf_node_creation(self):
        """Test creating a leaf node."""
        node = MerkleNode(
            hash="abc123",
            file_path=Path("test.py"),
            content_hash="abc123",
        )

        assert node.hash == "abc123"
        assert node.file_path == Path("test.py")
        assert node.content_hash == "abc123"
        assert node.is_leaf()
        assert len(node.children) == 0

    def test_internal_node_creation(self):
        """Test creating an internal node."""
        child1 = MerkleNode(hash="hash1", file_path=Path("file1.py"), content_hash="hash1")
        child2 = MerkleNode(hash="hash2", file_path=Path("file2.py"), content_hash="hash2")

        parent = MerkleNode(hash="parenthash", children=[child1, child2])

        assert parent.hash == "parenthash"
        assert not parent.is_leaf()
        assert len(parent.children) == 2
        assert parent.file_path is None

    def test_node_equality(self):
        """Test node equality based on hash."""
        node1 = MerkleNode(hash="abc123")
        node2 = MerkleNode(hash="abc123")
        node3 = MerkleNode(hash="def456")

        assert node1 == node2
        assert node1 != node3
        assert node1 != "not a node"

    def test_node_hashability(self):
        """Test that nodes can be used in sets and dicts."""
        node1 = MerkleNode(hash="abc123")
        node2 = MerkleNode(hash="def456")

        node_set = {node1, node2}
        assert len(node_set) == 2

        node_dict = {node1: "value1"}
        assert node_dict[node1] == "value1"


class TestMerkleTree:
    """Test cases for MerkleTree."""

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory with test files."""
        # Create test files
        (tmp_path / "file1.py").write_text("content1")
        (tmp_path / "file2.py").write_text("content2")
        (tmp_path / "file3.py").write_text("content3")

        # Create subdirectory with files
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "file4.py").write_text("content4")
        (subdir / "file5.py").write_text("content5")

        return tmp_path

    @pytest.fixture
    def test_files(self, temp_dir: Path) -> list[Path]:
        """Get list of test files."""
        return [
            temp_dir / "file1.py",
            temp_dir / "file2.py",
            temp_dir / "file3.py",
            temp_dir / "subdir" / "file4.py",
            temp_dir / "subdir" / "file5.py",
        ]

    @pytest.fixture
    def merkle_tree(self) -> MerkleTree:
        """Create a Merkle tree instance."""
        return MerkleTree()

    def test_build_empty_tree(self, merkle_tree: MerkleTree):
        """Test building an empty tree."""
        root = merkle_tree.build_tree([])

        assert root is not None
        assert merkle_tree.get_root_hash() is not None
        assert merkle_tree.is_empty() is False  # Root exists but represents empty tree

    def test_build_single_file(self, merkle_tree: MerkleTree, tmp_path: Path):
        """Test building a tree with a single file."""
        test_file = tmp_path / "test.py"
        test_file.write_text("hello world")

        root = merkle_tree.build_tree([test_file])

        assert root is not None
        assert merkle_tree.get_root_hash() is not None
        assert not merkle_tree.is_empty()

    def test_build_multiple_files(self, merkle_tree: MerkleTree, test_files: list[Path]):
        """Test building a tree with multiple files."""
        root = merkle_tree.build_tree(test_files)

        assert root is not None
        assert merkle_tree.get_root_hash() is not None
        assert not merkle_tree.is_empty()

    def test_file_content_hashing(self, merkle_tree: MerkleTree, tmp_path: Path):
        """Test that file content is hashed correctly."""
        test_file = tmp_path / "test.py"
        content = "hello world"
        test_file.write_text(content)

        # Expected hash
        expected_hash = hashlib.sha256(content.encode()).hexdigest()

        merkle_tree.build_tree([test_file])

        # Verify the hash matches
        files_dict = merkle_tree._collect_files(merkle_tree.root)
        assert files_dict[test_file] == expected_hash

    def test_get_diff_no_changes(self, merkle_tree: MerkleTree, test_files: list[Path]):
        """Test diffing identical trees."""
        old_tree = MerkleTree()
        old_tree.build_tree(test_files)

        new_tree = MerkleTree()
        new_tree.build_tree(test_files)

        changed = new_tree.get_diff(old_tree.root, new_tree.root)
        assert len(changed) == 0

    def test_get_diff_modified_file(self, merkle_tree: MerkleTree, test_files: list[Path], tmp_path: Path):
        """Test detecting a modified file."""
        old_tree = MerkleTree()
        old_tree.build_tree(test_files)

        # Modify a file
        test_files[0].write_text("new content")

        new_tree = MerkleTree()
        new_tree.build_tree(test_files)

        changed = new_tree.get_diff(old_tree.root, new_tree.root)
        assert test_files[0] in changed

    def test_get_diff_added_file(self, merkle_tree: MerkleTree, test_files: list[Path], tmp_path: Path):
        """Test detecting an added file."""
        old_tree = MerkleTree()
        old_tree.build_tree(test_files[:3])  # Only first 3 files

        # Add new file
        new_file = tmp_path / "new_file.py"
        new_file.write_text("new content")
        all_files = test_files + [new_file]

        new_tree = MerkleTree()
        new_tree.build_tree(all_files)

        changed = new_tree.get_diff(old_tree.root, new_tree.root)
        assert new_file in changed

    def test_get_diff_removed_file(self, merkle_tree: MerkleTree, test_files: list[Path]):
        """Test detecting a removed file."""
        old_tree = MerkleTree()
        old_tree.build_tree(test_files)

        # Remove a file
        new_tree = MerkleTree()
        new_tree.build_tree(test_files[1:])  # Skip first file

        changed = new_tree.get_diff(old_tree.root, new_tree.root)
        assert test_files[0] in changed

    def test_collect_files(self, merkle_tree: MerkleTree, test_files: list[Path]):
        """Test collecting all files from a tree."""
        merkle_tree.build_tree(test_files)

        files = merkle_tree._collect_files(merkle_tree.root)

        assert len(files) == len(test_files)
        for file_path in test_files:
            assert file_path in files
            assert isinstance(files[file_path], str)
            assert len(files[file_path]) == 64  # SHA-256 hex length

    def test_save_and_load(self, merkle_tree: MerkleTree, test_files: list[Path], tmp_path: Path):
        """Test saving and loading tree state."""
        merkle_tree.build_tree(test_files)

        state_file = tmp_path / "merkle_state.json"
        merkle_tree.save_to_disk(state_file)

        # Verify file was created
        assert state_file.exists()

        # Load and verify
        loaded_tree = MerkleTree.load_from_disk(state_file)

        assert loaded_tree.get_root_hash() == merkle_tree.get_root_hash()

        # Verify files match
        original_files = merkle_tree._collect_files(merkle_tree.root)
        loaded_files = loaded_tree._collect_files(loaded_tree.root)

        assert original_files == loaded_files

    def test_load_nonexistent_file(self):
        """Test loading from a non-existent file."""
        with pytest.raises(FileNotFoundError):
            MerkleTree.load_from_disk(Path("/nonexistent/path/state.json"))

    def test_load_invalid_json(self, tmp_path: Path):
        """Test loading from an invalid JSON file."""
        invalid_file = tmp_path / "invalid.json"
        invalid_file.write_text("not valid json")

        with pytest.raises(ValueError, match="Invalid tree state file format"):
            MerkleTree.load_from_disk(invalid_file)

    def test_load_unsupported_version(self, tmp_path: Path):
        """Test loading from an unsupported version."""
        state_file = tmp_path / "old_version.json"
        state_data = {
            "root": None,
            "version": "0.5",  # Unsupported version
        }

        with open(state_file, "w") as f:
            json.dump(state_data, f)

        with pytest.raises(ValueError, match="Unsupported tree state version"):
            MerkleTree.load_from_disk(state_file)

    def test_hash_nonexistent_file(self, merkle_tree: MerkleTree, tmp_path: Path):
        """Test hashing a non-existent file."""
        nonexistent = tmp_path / "does_not_exist.py"

        with pytest.raises(FileNotFoundError):
            merkle_tree._hash_file_content(nonexistent)

    def test_find_common_prefix(self, merkle_tree: MerkleTree):
        """Test finding common path prefix."""
        paths = [
            Path("/home/user/project/src/file1.py"),
            Path("/home/user/project/src/file2.py"),
            Path("/home/user/project/tests/test1.py"),
        ]

        common = merkle_tree._find_common_prefix(paths)
        assert common == Path("/home/user/project")

    def test_find_common_prefix_no_common(self, merkle_tree: MerkleTree):
        """Test finding common prefix when there is none."""
        paths = [
            Path("/home/user/project/file.py"),
            Path("/opt/other/project/file.py"),
        ]

        common = merkle_tree._find_common_prefix(paths)
        assert common == Path(".")

    def test_hierarchy_building(self, merkle_tree: MerkleTree, test_files: list[Path]):
        """Test hierarchical tree structure."""
        merkle_tree.build_tree(test_files)

        # Verify root is not a leaf
        assert not merkle_tree.root.is_leaf()

        # Verify we can traverse and collect files
        files = merkle_tree._collect_files(merkle_tree.root)
        assert len(files) == len(test_files)


class TestMerkleTreeManager:
    """Test cases for MerkleTreeManager."""

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory with test files."""
        (tmp_path / "file1.py").write_text("content1")
        (tmp_path / "file2.py").write_text("content2")

        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "file3.py").write_text("content3")

        return tmp_path

    @pytest.fixture
    def test_files(self, temp_dir: Path) -> list[Path]:
        """Get list of test files."""
        return [
            temp_dir / "file1.py",
            temp_dir / "file2.py",
            temp_dir / "subdir" / "file3.py",
        ]

    @pytest.fixture
    def state_file(self, tmp_path: Path) -> Path:
        """Get state file path."""
        return tmp_path / "merkle_state.json"

    @pytest.fixture
    def manager(self, state_file: Path) -> MerkleTreeManager:
        """Create a MerkleTreeManager instance."""
        return MerkleTreeManager(state_file)

    def test_initialization(self, manager: MerkleTreeManager, test_files: list[Path]):
        """Test initializing a new tree."""
        tree = manager.initialize(test_files)

        assert tree is not None
        assert manager.current_tree is not None
        assert manager.state_file.exists()

    def test_update_no_changes(self, manager: MerkleTreeManager, test_files: list[Path]):
        """Test updating with no changes."""
        manager.initialize(test_files)
        changed = manager.update(test_files)

        assert len(changed) == 0

    def test_update_with_changes(self, manager: MerkleTreeManager, test_files: list[Path], temp_dir: Path):
        """Test updating with file changes."""
        manager.initialize(test_files)

        # Modify a file
        test_files[0].write_text("new content")

        changed = manager.update(test_files)
        assert test_files[0] in changed

    def test_update_first_call(self, manager: MerkleTreeManager, test_files: list[Path]):
        """Test that first update call initializes the tree."""
        # First update should initialize
        changed = manager.update(test_files)
        assert len(changed) == 0  # No changes on first init
        assert manager.current_tree is not None

    def test_get_changes_categorized(self, manager: MerkleTreeManager, test_files: list[Path], temp_dir: Path):
        """Test getting categorized changes."""
        manager.initialize(test_files)

        # Modify existing file
        test_files[0].write_text("modified")

        # Add new file
        new_file = temp_dir / "new.py"
        new_file.write_text("new file")
        updated_files = test_files + [new_file]

        # Remove a file (by not including it)
        added, modified, removed = manager.get_changes(updated_files[:-1])

        assert len(added) >= 1  # At least the new file
        assert test_files[0] in modified
        assert len(removed) >= 1  # At least one removed

    def test_load_state(self, manager: MerkleTreeManager, test_files: list[Path]):
        """Test loading state from disk."""
        manager.initialize(test_files)

        # Create new manager and load state
        new_manager = MerkleTreeManager(manager.state_file)
        loaded_tree = new_manager.load_state()

        assert loaded_tree is not None
        assert loaded_tree.get_root_hash() == manager.current_tree.get_root_hash()

    def test_load_no_state(self, manager: MerkleTreeManager):
        """Test loading when no state exists."""
        loaded = manager.load_state()
        assert loaded is None

    def test_persistence_across_managers(self, test_files: list[Path], state_file: Path):
        """Test that state persists across different manager instances."""
        # First manager
        manager1 = MerkleTreeManager(state_file)
        manager1.initialize(test_files)
        original_hash = manager1.current_tree.get_root_hash()

        # Second manager loads the state
        manager2 = MerkleTreeManager(state_file)
        loaded_tree = manager2.load_state()

        assert loaded_tree is not None
        assert loaded_tree.get_root_hash() == original_hash


class TestEdgeCases:
    """Test edge cases and error conditions."""

    def test_empty_file_list(self):
        """Test building tree with empty file list."""
        tree = MerkleTree()
        root = tree.build_tree([])

        assert root is not None

    def test_single_empty_file(self, tmp_path: Path):
        """Test building tree with a single empty file."""
        empty_file = tmp_path / "empty.py"
        empty_file.write_text("")

        tree = MerkleTree()
        root = tree.build_tree([empty_file])

        assert root is not None
        # Empty file should still have a hash
        files = tree._collect_files(root)
        assert empty_file in files
        assert len(files[empty_file]) == 64  # SHA-256 of empty content

    def test_large_file(self, tmp_path: Path):
        """Test hashing a large file."""
        large_file = tmp_path / "large.py"
        # Write 1MB of data
        large_file.write_text("x" * (1024 * 1024))

        tree = MerkleTree()
        root = tree.build_tree([large_file])

        assert root is not None
        files = tree._collect_files(root)
        assert large_file in files

    def test_binary_file(self, tmp_path: Path):
        """Test hashing a binary file."""
        binary_file = tmp_path / "binary.bin"
        binary_file.write_bytes(bytes(range(256)))

        tree = MerkleTree()
        root = tree.build_tree([binary_file])

        assert root is not None
        files = tree._collect_files(root)
        assert binary_file in files

    def test_unicode_content(self, tmp_path: Path):
        """Test hashing file with unicode content."""
        unicode_file = tmp_path / "unicode.py"
        unicode_file.write_text("Hello 世界 🌍")

        tree = MerkleTree()
        root = tree.build_tree([unicode_file])

        assert root is not None
        files = tree._collect_files(root)
        assert unicode_file in files

    def test_files_with_same_content(self, tmp_path: Path):
        """Test that files with same content have same hash."""
        file1 = tmp_path / "file1.py"
        file2 = tmp_path / "file2.py"
        content = "same content"

        file1.write_text(content)
        file2.write_text(content)

        tree = MerkleTree()
        tree.build_tree([file1, file2])

        files = tree._collect_files(tree.root)
        assert files[file1] == files[file2]

    def test_deeply_nested_directory(self, tmp_path: Path):
        """Test building tree with deeply nested directories."""
        deep_dir = tmp_path / "a" / "b" / "c" / "d" / "e"
        deep_dir.mkdir(parents=True)
        deep_file = deep_dir / "deep.py"
        deep_file.write_text("deep content")

        tree = MerkleTree()
        root = tree.build_tree([deep_file])

        assert root is not None
        files = tree._collect_files(root)
        assert deep_file in files
