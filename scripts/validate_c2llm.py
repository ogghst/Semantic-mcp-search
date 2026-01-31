#!/usr/bin/env python3
"""
Validation script for C2LLM implementation.

Checks that the implementation meets all requirements without requiring
the actual c2llm library to be installed.
"""

import ast
import sys
from pathlib import Path

def check_file_exists(filepath):
    """Check if a file exists."""
    path = Path(filepath)
    if path.exists():
        print(f"✓ File exists: {filepath}")
        return True
    else:
        print(f"✗ File missing: {filepath}")
        return False

def check_class_definition(filepath, class_name):
    """Check if a class is defined in a file."""
    with open(filepath, 'r') as f:
        tree = ast.parse(f.read())

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            print(f"✓ Class {class_name} found in {filepath}")

            # Check inheritance
            if node.bases:
                base_name = None
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        base_name = base.id
                    elif isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name):
                        base_name = base.value.id

                if base_name:
                    print(f"  - Inherits from: {base_name}")

            # Check methods
            methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
            print(f"  - Methods: {', '.join(methods)}")

            return True

    print(f"✗ Class {class_name} not found in {filepath}")
    return False

def check_method_signature(filepath, class_name, method_name, expected_params):
    """Check if a method has the correct signature."""
    with open(filepath, 'r') as f:
        tree = ast.parse(f.read())

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    params = [arg.arg for arg in item.args.args]
                    # Filter out 'self'
                    params = [p for p in params if p != 'self']

                    if set(params) == set(expected_params):
                        print(f"✓ Method {class_name}.{method_name} has correct signature")
                        return True
                    else:
                        print(f"✗ Method {class_name}.{method_name} has wrong signature")
                        print(f"  Expected: {expected_params}")
                        print(f"  Found: {params}")
                        return False

    print(f"✗ Method {class_name}.{method_name} not found")
    return False

def check_features(filepath):
    """Check for specific features in the implementation."""
    with open(filepath, 'r') as f:
        content = f.read()

    features = {
        'LRU cache': 'lru_cache' in content,
        'SHA-256 hashing': 'sha256' in content or 'SHA256' in content,
        'Batch processing': 'batch_size' in content,
        'Model lazy loading': '_load_model' in content,
        'Cache management': 'clear_cache' in content or 'cache_clear' in content,
        'Warmup method': 'warmup' in content,
        'Error handling': 'try:' in content and 'except' in content,
    }

    print("\nFeature check:")
    for feature, present in features.items():
        status = "✓" if present else "✗"
        print(f"  {status} {feature}")

    return all(features.values())

def main():
    """Run all validation checks."""
    print("=" * 60)
    print("C2LLM Embedding Provider Validation")
    print("=" * 60)

    base_dir = Path("/home/nicola/dev/Semantic-mcp-search")

    # Check file structure
    print("\n1. File Structure:")
    print("-" * 60)
    files = [
        "src/semantic_search/embeddings/base.py",
        "src/semantic_search/embeddings/c2llm.py",
        "tests/unit/test_c2llm.py",
    ]

    all_files_exist = all(check_file_exists(base_dir / f) for f in files)

    # Check base class
    print("\n2. Base Class Definition:")
    print("-" * 60)
    base_ok = check_class_definition(
        base_dir / "src/semantic_search/embeddings/base.py",
        "EmbeddingProvider"
    )

    # Check C2LLM class
    print("\n3. C2LLM Provider Class:")
    print("-" * 60)
    c2llm_ok = check_class_definition(
        base_dir / "src/semantic_search/embeddings/c2llm.py",
        "C2LLMEmbeddingProvider"
    )

    # Check method signatures
    print("\n4. Method Signatures:")
    print("-" * 60)
    sig_ok = (
        check_method_signature(
            base_dir / "src/semantic_search/embeddings/base.py",
            "EmbeddingProvider",
            "embed",
            ["text"]
        ) and
        check_method_signature(
            base_dir / "src/semantic_search/embeddings/base.py",
            "EmbeddingProvider",
            "embed_batch",
            ["texts"]
        ) and
        check_method_signature(
            base_dir / "src/semantic_search/embeddings/base.py",
            "EmbeddingProvider",
            "get_dimension",
            []
        )
    )

    # Check features
    print("\n5. Feature Implementation:")
    print("-" * 60)
    features_ok = check_features(base_dir / "src/semantic_search/embeddings/c2llm.py")

    # Summary
    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)

    checks = [
        ("File structure", all_files_exist),
        ("Base class definition", base_ok),
        ("C2LLM class definition", c2llm_ok),
        ("Method signatures", sig_ok),
        ("Feature implementation", features_ok),
    ]

    all_pass = all(result for _, result in checks)

    for name, result in checks:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")

    print("\n" + "=" * 60)
    if all_pass:
        print("ALL CHECKS PASSED ✓")
        return 0
    else:
        print("SOME CHECKS FAILED ✗")
        return 1

if __name__ == "__main__":
    sys.exit(main())
