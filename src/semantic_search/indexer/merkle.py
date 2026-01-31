"""
Merkle Tree Indexer for Change Detection

This module implements a Merkle tree-based indexing system for efficient change detection
in file collections. It provides content-based hashing and tree-level diffing capabilities.

Architecture:
- MerkleNode: Represents a node in the Merkle tree with hash and children
- MerkleTree: Manages tree construction, diffing, and persistence
- MerkleTreeManager: High-level manager with automatic persistence
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


class MerkleNode:
    """
    A node in the Merkle tree.

    Each node stores a hash derived from its content (for leaf nodes) or from
    the combined hashes of its children (for internal nodes).

    Attributes:
        hash: The SHA-256 hash of this node's content or combined children
        children: List of child MerkleNode objects (empty for leaf nodes)
        file_path: The file path this node represents (None for internal nodes)
        content_hash: The hash of the actual file content (for leaf nodes)
    """

    def __init__(
        self,
        hash: str,
        children: Optional[List[MerkleNode]] = None,
        file_path: Optional[Path] = None,
        content_hash: Optional[str] = None,
    ):
        """
        Initialize a Merkle node.

        Args:
            hash: The hash value for this node
            children: List of child nodes (None for leaf nodes)
            file_path: File path this node represents
            content_hash: Hash of the file content (leaf nodes only)
        """
        self.hash = hash
        self.children: List[MerkleNode] = children if children is not None else []
        self.file_path = file_path
        self.content_hash = content_hash

    def is_leaf(self) -> bool:
        """Check if this node is a leaf node (has no children)."""
        return len(self.children) == 0

    def __eq__(self, other: Any) -> bool:
        """Check equality based on hash value."""
        if not isinstance(other, MerkleNode):
            return False
        return self.hash == other.hash

    def __hash__(self) -> int:
        """Make node hashable for use in sets and dicts."""
        return hash(self.hash)

    def __repr__(self) -> str:
        """String representation of the node."""
        if self.file_path:
            return f"MerkleNode(hash={self.hash[:8]}..., file={self.file_path})"
        return f"MerkleNode(hash={self.hash[:8]}..., children={len(self.children)})"


class MerkleTree:
    """
    Merkle tree for efficient change detection in file collections.

    The tree organizes files in a hierarchical structure where each parent node's
    hash is derived from its children's hashes. This allows efficient detection
    of changes at any level of the hierarchy.

    Features:
    - Content-based file hashing
    - Tree-level diffing
    - Persistent state storage
    - Efficient change detection
    """

    def __init__(self, root: Optional[MerkleNode] = None):
        """
        Initialize the Merkle tree.

        Args:
            root: The root node of the tree (None for empty tree)
        """
        self.root = root

    def build_tree(self, files: List[Path]) -> MerkleNode:
        """
        Build a Merkle tree from a list of file paths.

        Files are organized in a hierarchical structure based on their directory
        structure. Each file's hash is computed from its content, and parent
        directory hashes are computed from their children.

        Args:
            files: List of file paths to include in the tree

        Returns:
            The root node of the constructed Merkle tree

        Raises:
            FileNotFoundError: If a file doesn't exist
            IOError: If a file cannot be read
        """
        if not files:
            # Empty tree
            self.root = MerkleNode(hash=self._compute_hash(b""))
            return self.root

        # Group files by directory hierarchy
        file_dict = {file: file for file in files}
        root_node = self._build_hierarchy(file_dict)
        self.root = root_node
        return root_node

    def _build_hierarchy(self, files: Dict[Path, Path], current_depth: int = 0) -> MerkleNode:
        """
        Build the hierarchical tree structure from files.

        Args:
            files: Dictionary mapping file paths to themselves
            current_depth: Current depth in the tree (for recursion)

        Returns:
            The root node of the hierarchy
        """
        if not files:
            return MerkleNode(hash=self._compute_hash(b""))

        # Find common path prefix
        common_prefix = self._find_common_prefix(list(files.keys()))

        if common_prefix == Path(".") or len(files) == 1:
            # No common prefix or single file, create leaf nodes
            children = []
            for file_path in sorted(files.keys()):
                content_hash = self._hash_file_content(file_path)
                children.append(
                    MerkleNode(
                        hash=content_hash,
                        file_path=file_path,
                        content_hash=content_hash,
                    )
                )
            return self._create_internal_node(children)

        # Group files by their next directory level
        groups: Dict[Path, Dict[Path, Path]] = {}
        for file_path in files.keys():
            try:
                relative_path = file_path.relative_to(common_prefix)
                next_level = relative_path.parts[0] if relative_path.parts else "."
                group_key = common_prefix / next_level
            except ValueError:
                group_key = file_path

            if group_key not in groups:
                groups[group_key] = {}
            groups[group_key][file_path] = file_path

        # Recursively build subtrees
        children = []
        for group_key, group_files in groups.items():
            if group_key in group_files and len(group_files) == 1:
                # This is a file
                file_path = group_key
                content_hash = self._hash_file_content(file_path)
                children.append(
                    MerkleNode(
                        hash=content_hash,
                        file_path=file_path,
                        content_hash=content_hash,
                    )
                )
            else:
                # This is a directory
                child_node = self._build_hierarchy(group_files, current_depth + 1)
                children.append(child_node)

        return self._create_internal_node(children)

    def _find_common_prefix(self, paths: List[Path]) -> Path:
        """
        Find the common prefix path among all given paths.

        Args:
            paths: List of file paths

        Returns:
            The common prefix path
        """
        if not paths:
            return Path(".")

        if len(paths) == 1:
            return paths[0].parent

        common = paths[0]
        for path in paths[1:]:
            common = self._get_common_path(common, path)
            if common == Path("."):
                break

        return common

    def _get_common_path(self, path1: Path, path2: Path) -> Path:
        """
        Get the common path between two paths.

        Args:
            path1: First path
            path2: Second path

        Returns:
            The common path prefix
        """
        parts1 = path1.parts
        parts2 = path2.parts

        common_parts = []
        for p1, p2 in zip(parts1, parts2):
            if p1 == p2:
                common_parts.append(p1)
            else:
                break

        return Path(*common_parts) if common_parts else Path(".")

    def _create_internal_node(self, children: List[MerkleNode]) -> MerkleNode:
        """
        Create an internal node by combining child hashes.

        Args:
            children: List of child nodes

        Returns:
            A new internal node with computed hash
        """
        if not children:
            return MerkleNode(hash=self._compute_hash(b""))

        # Sort children by hash for consistent ordering
        sorted_children = sorted(children, key=lambda n: n.hash)
        combined_hashes = "".join(node.hash for node in sorted_children).encode()
        node_hash = self._compute_hash(combined_hashes)

        return MerkleNode(hash=node_hash, children=sorted_children)

    def _hash_file_content(self, file_path: Path) -> str:
        """
        Compute the SHA-256 hash of a file's content.

        Args:
            file_path: Path to the file

        Returns:
            Hexadecimal hash string

        Raises:
            FileNotFoundError: If the file doesn't exist
            IOError: If the file cannot be read
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        hasher = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                # Read in chunks for memory efficiency
                for chunk in iter(lambda: f.read(8192), b""):
                    hasher.update(chunk)
        except IOError as e:
            raise IOError(f"Failed to read file {file_path}: {e}")

        return hasher.hexdigest()

    def _compute_hash(self, data: bytes) -> str:
        """
        Compute SHA-256 hash of data.

        Args:
            data: Bytes to hash

        Returns:
            Hexadecimal hash string
        """
        return hashlib.sha256(data).hexdigest()

    def get_diff(self, old_tree: MerkleNode, new_tree: MerkleNode) -> List[Path]:
        """
        Compute the difference between two Merkle trees.

        Identifies files that have been added, modified, or removed by comparing
        the tree structures and hashes at each level.

        Args:
            old_tree: Root node of the old tree
            new_tree: Root node of the new tree

        Returns:
            List of file paths that have changed (added, modified, or removed)
        """
        changed_files: List[Path] = []

        # Collect all files from both trees
        old_files = self._collect_files(old_tree)
        new_files = self._collect_files(new_tree)

        # Detect added and modified files
        for file_path, content_hash in new_files.items():
            if file_path not in old_files:
                # File was added
                changed_files.append(file_path)
            elif old_files[file_path] != content_hash:
                # File was modified
                changed_files.append(file_path)

        # Detect removed files
        for file_path in old_files:
            if file_path not in new_files:
                # File was removed
                changed_files.append(file_path)

        return sorted(changed_files)

    def _collect_files(self, node: MerkleNode) -> Dict[Path, str]:
        """
        Collect all file paths and their content hashes from a subtree.

        Args:
            node: Root node of the subtree

        Returns:
            Dictionary mapping file paths to content hashes
        """
        files: Dict[Path, str] = {}

        if node.is_leaf() and node.file_path:
            if node.content_hash:
                files[node.file_path] = node.content_hash
        else:
            for child in node.children:
                files.update(self._collect_files(child))

        return files

    def save_to_disk(self, path: Path) -> None:
        """
        Save the Merkle tree state to disk for persistence.

        The tree is serialized to JSON format with all necessary information
        for reconstruction.

        Args:
            path: Path where the tree state will be saved

        Raises:
            IOError: If the file cannot be written
        """
        try:
            tree_data = self._serialize_node(self.root) if self.root else None
            state = {
                "root": tree_data,
                "version": "1.0",
            }

            with open(path, "w") as f:
                json.dump(state, f, indent=2)
        except IOError as e:
            raise IOError(f"Failed to save tree state to {path}: {e}")

    def _serialize_node(self, node: MerkleNode) -> Dict[str, Any]:
        """
        Serialize a Merkle node to a dictionary.

        Args:
            node: Node to serialize

        Returns:
            Dictionary representation of the node
        """
        return {
            "hash": node.hash,
            "file_path": str(node.file_path) if node.file_path else None,
            "content_hash": node.content_hash,
            "children": [self._serialize_node(child) for child in node.children],
        }

    @classmethod
    def load_from_disk(cls, path: Path) -> MerkleTree:
        """
        Load a Merkle tree state from disk.

        Args:
            path: Path to the saved tree state

        Returns:
            A new MerkleTree instance loaded from disk

        Raises:
            FileNotFoundError: If the state file doesn't exist
            ValueError: If the state file is invalid
        """
        if not path.exists():
            raise FileNotFoundError(f"Tree state file not found: {path}")

        try:
            with open(path, "r") as f:
                state = json.load(f)
        except IOError as e:
            raise IOError(f"Failed to load tree state from {path}: {e}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid tree state file format: {e}")

        if state.get("version") != "1.0":
            raise ValueError(f"Unsupported tree state version: {state.get('version')}")

        root_node = cls._deserialize_node(state["root"]) if state.get("root") else None
        return cls(root=root_node)

    @classmethod
    def _deserialize_node(cls, data: Dict[str, Any]) -> MerkleNode:
        """
        Deserialize a dictionary to a Merkle node.

        Args:
            data: Dictionary representation of the node

        Returns:
            A MerkleNode instance
        """
        children = [cls._deserialize_node(child_data) for child_data in data.get("children", [])]
        return MerkleNode(
            hash=data["hash"],
            children=children,
            file_path=Path(data["file_path"]) if data.get("file_path") else None,
            content_hash=data.get("content_hash"),
        )

    def get_root_hash(self) -> Optional[str]:
        """
        Get the root hash of the tree.

        Returns:
            The root hash, or None if the tree is empty
        """
        return self.root.hash if self.root else None

    @staticmethod
    def hash_content(content: str) -> str:
        """
        Compute SHA-256 hash of text content.

        Args:
            content: Text content to hash

        Returns:
            Hexadecimal hash string
        """
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def is_empty(self) -> bool:
        """
        Check if the tree is empty.

        Returns:
            True if the tree has no nodes
        """
        return self.root is None


class MerkleTreeManager:
    """
    High-level manager for Merkle tree operations with automatic persistence.

    This class provides a convenient interface for managing Merkle trees,
    automatically handling state persistence and diff operations.
    """

    def __init__(self, state_file: Path):
        """
        Initialize the manager.

        Args:
            state_file: Path to the file where tree state is persisted
        """
        self.state_file = state_file
        self.current_tree: Optional[MerkleTree] = None

    def initialize(self, files: List[Path]) -> MerkleTree:
        """
        Initialize a new Merkle tree from the given files.

        Args:
            files: List of file paths to index

        Returns:
            The newly created Merkle tree
        """
        self.current_tree = MerkleTree()
        self.current_tree.build_tree(files)
        self._save_state()
        return self.current_tree

    def update(self, files: List[Path]) -> List[Path]:
        """
        Update the Merkle tree and return the list of changed files.

        Args:
            files: Current list of file paths

        Returns:
            List of file paths that have changed
        """
        if self.current_tree is None:
            # First initialization
            self.initialize(files)
            return []

        # Build new tree
        new_tree = MerkleTree()
        new_tree.build_tree(files)

        # Compute diff
        if self.current_tree.root:
            changed_files = new_tree.get_diff(self.current_tree.root, new_tree.root)
        else:
            changed_files = self._collect_all_files(new_tree.root) if new_tree.root else []

        # Update current tree
        self.current_tree = new_tree
        self._save_state()

        return changed_files

    def _collect_all_files(self, node: MerkleNode) -> List[Path]:
        """Collect all file paths from a tree node."""
        if node.is_leaf() and node.file_path:
            return [node.file_path]
        files = []
        for child in node.children:
            files.extend(self._collect_all_files(child))
        return files

    def load_state(self) -> Optional[MerkleTree]:
        """
        Load the previous tree state from disk.

        Returns:
            The loaded MerkleTree, or None if no state exists
        """
        if not self.state_file.exists():
            return None

        try:
            self.current_tree = MerkleTree.load_from_disk(self.state_file)
            return self.current_tree
        except (FileNotFoundError, ValueError, IOError):
            return None

    def _save_state(self) -> None:
        """Save the current tree state to disk."""
        if self.current_tree:
            self.current_tree.save_to_disk(self.state_file)

    def get_changes(self, files: List[Path]) -> Tuple[List[Path], List[Path], List[Path]]:
        """
        Get added, modified, and removed files compared to the previous state.

        Args:
            files: Current list of file paths

        Returns:
            Tuple of (added_files, modified_files, removed_files)
        """
        old_files: Dict[Path, str] = {}
        if self.current_tree and self.current_tree.root:
            old_files = self.current_tree._collect_files(self.current_tree.root)

        # Build new tree temporarily
        new_tree = MerkleTree()
        new_tree.build_tree(files)
        new_files = new_tree._collect_files(new_tree.root) if new_tree.root else {}

        # Categorize changes
        added_files = [f for f in new_files if f not in old_files]
        removed_files = [f for f in old_files if f not in new_files]
        modified_files = [f for f in new_files if f in old_files and old_files[f] != new_files[f]]

        return sorted(added_files), sorted(modified_files), sorted(removed_files)
