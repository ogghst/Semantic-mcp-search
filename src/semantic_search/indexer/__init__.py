"""
Indexing Module

Provides file indexing, Merkle tree generation, and change tracking
for semantic search repositories.
"""

from .merkle import MerkleTree, MerkleNode
from .pipeline import IndexingPipeline, IndexingStats
from .watcher import FileWatcher, FileChangeEvent, ChangeType
from .scheduler import (
    IndexingScheduler,
    SchedulerState,
    TaskPriority,
    SchedulerMetrics,
    IndexingTask
)

__all__ = [
    "MerkleTree",
    "MerkleNode",
    "IndexingPipeline",
    "IndexingStats",
    "FileWatcher",
    "FileChangeEvent",
    "ChangeType",
    "IndexingScheduler",
    "SchedulerState",
    "TaskPriority",
    "SchedulerMetrics",
    "IndexingTask",
]
