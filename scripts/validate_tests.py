#!/usr/bin/env python3
"""
Test Infrastructure Validation Script

This script validates that the test infrastructure is properly set up.
Run this to verify all test files, fixtures, and configurations are correct.
"""

import sys
from pathlib import Path


def check_file_exists(path: Path, description: str) -> bool:
    """Check if a file exists and print status."""
    if path.exists():
        print(f"  ✓ {description}: {path}")
        return True
    else:
        print(f"  ✗ {description}: {path} (MISSING)")
        return False


def validate_test_infrastructure():
    """
    Validate all test infrastructure components.

    Returns:
        True if all checks pass, False otherwise.
    """
    print("=" * 60)
    print("Semantic MCP Search - Test Infrastructure Validation")
    print("=" * 60)

    project_root = Path(__file__).parent.parent
    tests_dir = project_root / "tests"
    all_passed = True

    # Check core configuration files
    print("\n📋 Core Configuration Files:")
    all_passed &= check_file_exists(
        project_root / "pytest.ini",
        "Pytest configuration"
    )
    all_passed &= check_file_exists(
        project_root / ".coveragerc",
        "Coverage configuration"
    )
    all_passed &= check_file_exists(
        project_root / "requirements-test.txt",
        "Test dependencies"
    )

    # Check test directory structure
    print("\n📂 Test Directory Structure:")
    all_passed &= check_file_exists(
        tests_dir / "__init__.py",
        "Tests package"
    )
    all_passed &= check_file_exists(
        tests_dir / "conftest.py",
        "Pytest fixtures"
    )
    all_passed &= check_file_exists(
        tests_dir / "README.md",
        "Test documentation"
    )

    # Check subdirectories
    print("\n📁 Test Subdirectories:")
    for subdir in ["unit", "integration", "fixtures"]:
        all_passed &= check_file_exists(
            tests_dir / subdir / "__init__.py",
            f"{subdir.capitalize()} package"
        )

    # Check fixtures
    print("\n🔧 Test Fixtures:")
    all_passed &= check_file_exists(
        tests_dir / "fixtures" / "sample_code.py",
        "Sample code fixture"
    )

    # Check unit tests
    print("\n🧪 Unit Tests:")
    test_files = list((tests_dir / "unit").glob("test_*.py"))
    if test_files:
        for test_file in test_files:
            check_file_exists(test_file, f"Unit test: {test_file.name}")
    else:
        print("  ⚠ No unit tests found yet (expected during initial setup)")

    # Check integration tests
    print("\n🔗 Integration Tests:")
    integration_files = list((tests_dir / "integration").glob("test_*.py"))
    if integration_files:
        for test_file in integration_files:
            check_file_exists(test_file, f"Integration test: {test_file.name}")
    else:
        print("  ⚠ No integration tests found yet (expected during initial setup)")

    # Validate conftest.py has required fixtures
    print("\n✨ Conftest.py Fixtures:")
    conftest_path = tests_dir / "conftest.py"
    if conftest_path.exists():
        content = conftest_path.read_text()
        required_fixtures = [
            "test_settings",
            "temp_dir",
            "sample_python_function",
            "mock_vector_store",
            "mock_embedding_provider",
        ]

        for fixture_name in required_fixtures:
            if f"def {fixture_name}" in content:
                print(f"  ✓ Fixture: {fixture_name}")
            else:
                print(f"  ✗ Fixture: {fixture_name} (MISSING)")
                all_passed = False
    else:
        print("  ✗ conftest.py not found")
        all_passed = False

    # Check pytest configuration
    print("\n⚙️  Pytest Configuration:")
    pytest_ini = project_root / "pytest.ini"
    if pytest_ini.exists():
        content = pytest_ini.read_text()
        checks = [
            ("testpaths", "Test path configuration"),
            ("asyncio_mode", "Asyncio mode"),
            ("markers", "Test markers"),
        ]

        for key, description in checks:
            if key in content:
                print(f"  ✓ {description}")
            else:
                print(f"  ✗ {description} (MISSING)")
                all_passed = False

    # Check coverage configuration
    print("\n📊 Coverage Configuration:")
    coveragerc = project_root / ".coveragerc"
    if coveragerc.exists():
        content = coveragerc.read_text()
        checks = [
            ("[run]", "Coverage run section"),
            ("[report]", "Coverage report section"),
            ("branch = True", "Branch coverage enabled"),
            ("source = src", "Source path configured"),
        ]

        for key, description in checks:
            if key in content:
                print(f"  ✓ {description}")
            else:
                print(f"  ✗ {description} (MISSING)")
                all_passed = False

    # Summary
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ All checks passed! Test infrastructure is ready.")
        print("\nNext steps:")
        print("  1. Install test dependencies: pip install -r requirements-test.txt")
        print("  2. Run tests: pytest")
        print("  3. Run with coverage: pytest --cov=src --cov-report=html")
        return 0
    else:
        print("⚠️  Some checks failed. Please review the output above.")
        return 1


def main():
    """Main entry point."""
    sys.exit(validate_test_infrastructure())


if __name__ == "__main__":
    main()
