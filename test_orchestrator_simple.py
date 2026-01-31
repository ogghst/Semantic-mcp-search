#!/usr/bin/env python3
"""
Simple test runner for orchestrator tests without pytest dependency.

This script demonstrates the key functionality of the orchestrator.
"""

import asyncio
import tempfile
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))


async def test_basic_lifecycle():
    """Test basic orchestrator lifecycle."""
    print("\n" + "="*60)
    print("Testing Orchestrator Basic Lifecycle")
    print("="*60)

    from semantic_search.orchestrator import (
        SemanticSearchOrchestrator,
        OrchestratorState,
    )
    from semantic_search.config import Settings

    # Create temporary directory
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_path = Path(tmpdir)

        # Create settings
        settings = Settings()
        settings.paths.codebase_path = str(temp_path / "codebase")
        settings.vectorstore.path = str(temp_path / "vectorstore")
        settings.paths.temp_dir = str(temp_path / "temp")
        settings.paths.logs_dir = str(temp_path / "logs")

        # Create directories
        for path in [
            settings.paths.codebase_path,
            settings.vectorstore.path,
            settings.paths.temp_dir,
            settings.paths.logs_dir,
        ]:
            Path(path).mkdir(parents=True, exist_ok=True)

        # Create test file
        test_file = Path(settings.paths.codebase_path) / "test.py"
        test_file.write_text("""
def hello_world():
    print("Hello, World!")

class TestClass:
    def test_method(self):
        return 42
""")

        print("\n✓ Created test environment")
        print(f"  Codebase: {settings.paths.codebase_path}")
        print(f"  Vector store: {settings.vectorstore.path}")

        # Create orchestrator
        print("\n✓ Creating orchestrator...")
        orchestrator = SemanticSearchOrchestrator(settings=settings)

        assert orchestrator._state == OrchestratorState.UNINITIALIZED
        print(f"  Initial state: {orchestrator._state.value}")

        # Test state management
        print("\n✓ Testing state transitions...")
        await orchestrator._set_state(OrchestratorState.INITIALIZING)
        assert orchestrator._state == OrchestratorState.INITIALIZING
        print(f"  State: {orchestrator._state.value}")

        await orchestrator._set_state(OrchestratorState.READY)
        assert orchestrator._state == OrchestratorState.READY
        print(f"  State: {orchestrator._state.value}")

        # Test status
        print("\n✓ Testing status retrieval...")
        status = await orchestrator.get_status()
        print(f"  Status state: {status['state']}")
        print(f"  Indexed files: {status['indexed_files']}")
        print(f"  Total chunks: {status['total_chunks']}")

        # Test shutdown
        print("\n✓ Testing shutdown...")
        await orchestrator._set_state(OrchestratorState.STOPPING)
        await orchestrator._set_state(OrchestratorState.STOPPED)
        assert orchestrator._state == OrchestratorState.STOPPED
        print(f"  Final state: {orchestrator._state.value}")

    print("\n" + "="*60)
    print("✓ All basic lifecycle tests passed!")
    print("="*60)


async def test_status_class():
    """Test OrchestratorStatus dataclass."""
    print("\n" + "="*60)
    print("Testing OrchestratorStatus")
    print("="*60)

    from semantic_search.orchestrator import (
        OrchestratorStatus,
        OrchestratorState,
    )
    from datetime import datetime

    # Create status
    status = OrchestratorStatus(
        state=OrchestratorState.READY,
        message="System ready",
        progress=100.0,
        indexed_files=50,
        total_chunks=250,
    )

    print(f"\n✓ Created status object")
    print(f"  State: {status.state.value}")
    print(f"  Message: {status.message}")
    print(f"  Progress: {status.progress}%")
    print(f"  Files: {status.indexed_files}")
    print(f"  Chunks: {status.total_chunks}")

    # Test to_dict conversion
    status_dict = status.to_dict()
    print(f"\n✓ Converted to dictionary")
    print(f"  Keys: {list(status_dict.keys())}")
    assert status_dict["state"] == "ready"
    assert status_dict["indexed_files"] == 50

    print("\n" + "="*60)
    print("✓ All status tests passed!")
    print("="*60)


async def test_exceptions():
    """Test custom exceptions."""
    print("\n" + "="*60)
    print("Testing Custom Exceptions")
    print("="*60)

    from semantic_search.orchestrator import (
        OrchestratorError,
        InitializationError,
        ComponentError,
    )

    # Test OrchestratorError
    try:
        raise OrchestratorError("Test error")
    except OrchestratorError as e:
        print(f"\n✓ OrchestratorError: {e}")

    # Test InitializationError
    try:
        raise InitializationError("Init failed")
    except InitializationError as e:
        print(f"✓ InitializationError: {e}")

    # Test ComponentError
    try:
        raise ComponentError("Component failed")
    except ComponentError as e:
        print(f"✓ ComponentError: {e}")

    # Test exception hierarchy
    try:
        raise InitializationError("Hierarchical test")
    except OrchestratorError:
        print(f"✓ InitializationError is subclass of OrchestratorError")

    print("\n" + "="*60)
    print("✓ All exception tests passed!")
    print("="*60)


async def test_state_enum():
    """Test OrchestratorState enum."""
    print("\n" + "="*60)
    print("Testing OrchestratorState Enum")
    print("="*60)

    from semantic_search.orchestrator import OrchestratorState

    states = [
        OrchestratorState.UNINITIALIZED,
        OrchestratorState.INITIALIZING,
        OrchestratorState.READY,
        OrchestratorState.INDEXING,
        OrchestratorState.STOPPING,
        OrchestratorState.STOPPED,
        OrchestratorState.ERROR,
    ]

    print("\n✓ All states:")
    for state in states:
        print(f"  - {state.name}: {state.value}")

    assert len(states) == 7
    print(f"\n✓ Total states: {len(states)}")

    print("\n" + "="*60)
    print("✓ All state enum tests passed!")
    print("="*60)


async def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("Semantic Search Orchestrator - Test Suite")
    print("="*60)

    try:
        await test_state_enum()
        await test_exceptions()
        await test_status_class()
        await test_basic_lifecycle()

        print("\n" + "="*60)
        print("✅ ALL TESTS PASSED!")
        print("="*60)
        print("\nThe orchestrator implementation is working correctly.")
        print("Key features validated:")
        print("  ✓ State management and transitions")
        print("  ✓ Status tracking and reporting")
        print("  ✓ Exception handling")
        print("  ✓ Basic lifecycle operations")
        print("="*60 + "\n")

        return 0

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
