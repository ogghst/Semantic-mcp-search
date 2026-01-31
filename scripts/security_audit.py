#!/usr/bin/env python3
"""
Security audit script for Semantic MCP Search.

Run this script to perform a comprehensive security audit including:
- Dependency vulnerability scanning
- Secret detection
- Configuration validation
- Security policy checks
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from semantic_search.security import SecretsScanner, is_safe_environment
from semantic_search.security.errors import SecurityError


def check_dependencies() -> tuple[bool, list[str]]:
    """Check for known vulnerable dependencies."""
    print("\n" + "=" * 60)
    print("📦 DEPENDENCY VULNERABILITY SCAN")
    print("=" * 60)

    issues = []

    try:
        import subprocess

        # Run pip-audit
        print("Running pip-audit...")
        result = subprocess.run(
            ["pip-audit", "--desc"],
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            issues.append("pip-audit found potential vulnerabilities")
            print(result.stdout)
        else:
            print("✓ No known vulnerabilities found")

    except FileNotFoundError:
        issues.append("pip-audit not installed. Run: pip install pip-audit")
        print("⚠️  pip-audit not installed")
    except subprocess.TimeoutExpired:
        issues.append("pip-audit timed out")
        print("⚠️  pip-audit timed out")
    except Exception as e:
        issues.append(f"pip-audit error: {e}")
        print(f"⚠️  Error running pip-audit: {e}")

    return len(issues) == 0, issues


def check_secrets() -> tuple[bool, list[str]]:
    """Scan for secrets in configuration files."""
    print("\n" + "=" * 60)
    print("🔑 SECRET DETECTION SCAN")
    print("=" * 60)

    scanner = SecretsScanner()
    issues = []

    # Files to scan
    files_to_check = [
        ".env.example",
        "config/*.yaml",
        "config/*.yml",
        "config/*.toml",
    ]

    for pattern in files_to_check:
        for file_path in Path(".").glob(pattern):
            if file_path.is_file():
                print(f"Scanning {file_path}...")
                findings = scanner.scan_file(file_path)
                if findings:
                    issues.extend([f"{file_path}: {finding}" for finding in findings])
                    for finding in findings:
                        print(f"  ⚠️  {finding}")
                else:
                    print(f"  ✓ No secrets detected")

    # Check .env.example specifically
    env_example = Path(".env.example")
    if env_example.exists():
        print("\nValidating .env.example...")
        is_safe, findings = scanner.validate_env_file(env_example)
        if not is_safe:
            issues.extend([f".env.example: {finding}" for finding in findings])
            print("  ⚠️  .env.example may contain real secrets!")
            for finding in findings:
                print(f"    - {finding}")
        else:
            print("  ✓ .env.example is safe (placeholders only)")

    return len(issues) == 0, issues


def check_code_security() -> tuple[bool, list[str]]:
    """Run security linting on code."""
    print("\n" + "=" * 60)
    print("🔍 CODE SECURITY LINTING")
    print("=" * 60)

    issues = []

    try:
        import subprocess

        # Run bandit
        print("Running bandit security linter...")
        result = subprocess.run(
            ["bandit", "-r", "src/", "-f", "screen"],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode == 1:  # Issues found
            issues.append("bandit found potential security issues")
            print(result.stdout)
        elif result.returncode == 0:
            print("✓ No security issues found by bandit")
        else:
            print(result.stdout)
            print(result.stderr)

    except FileNotFoundError:
        issues.append("bandit not installed. Run: pip install bandit[toml]")
        print("⚠️  bandit not installed")
    except subprocess.TimeoutExpired:
        issues.append("bandit timed out")
        print("⚠️  bandit timed out")
    except Exception as e:
        issues.append(f"bandit error: {e}")
        print(f"⚠️  Error running bandit: {e}")

    return len(issues) == 0, issues


def check_configuration() -> tuple[bool, list[str]]:
    """Validate security configuration."""
    print("\n" + "=" * 60)
    print("⚙️  CONFIGURATION VALIDATION")
    print("=" * 60)

    issues = []

    # Check if .env is accidentally committed
    env_file = Path(".env")
    if env_file.exists():
        issues.append(".env file should not be committed to git")
        print("⚠️  WARNING: .env file exists and may be committed")

        # Check if it's tracked by git
        try:
            result = subprocess.run(
                ["git", "ls-files", ".env"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.stdout.strip():
                issues.append(".env file is tracked by git - REMOVE IT!")
                print("❌ CRITICAL: .env is tracked by git!")
        except:
            pass
    else:
        print("✓ No .env file in repository")

    # Check for DEBUG mode in config
    config_files = list(Path(".").glob("*.env*")) + list(Path("config").glob("*"))
    for config_file in config_files:
        if config_file.is_file():
            content = config_file.read_text()
            if "DEBUG=true" in content or "DEBUG=True" in content:
                issues.append(f"{config_file}: DEBUG mode enabled")
                print(f"⚠️  {config_file}: DEBUG mode is enabled")

    print("✓ Configuration check complete")

    return len(issues) == 0, issues


def run_security_tests() -> tuple[bool, list[str]]:
    """Run security test suite."""
    print("\n" + "=" * 60)
    print("🧪 SECURITY TESTS")
    print("=" * 60)

    issues = []

    try:
        import subprocess

        print("Running security integration tests...")
        result = subprocess.run(
            ["pytest", "tests/integration/test_security.py", "-v"],
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            issues.append("Security tests failed")
            print(result.stdout)
        else:
            print("✓ All security tests passed")

    except FileNotFoundError:
        issues.append("pytest not found")
        print("⚠️  pytest not installed")
    except subprocess.TimeoutExpired:
        issues.append("Security tests timed out")
        print("⚠️  Tests timed out")
    except Exception as e:
        issues.append(f"Test error: {e}")
        print(f"⚠️  Error running tests: {e}")

    return len(issues) == 0, issues


def generate_report(results: list[tuple[bool, list[str]]]) -> None:
    """Generate final security report."""
    print("\n" + "=" * 60)
    print("📊 SECURITY AUDIT SUMMARY")
    print("=" * 60)

    categories = [
        "Dependency Vulnerabilities",
        "Secret Detection",
        "Code Security Linting",
        "Configuration Security",
        "Security Tests",
    ]

    total_issues = 0
    for i, (passed, issues) in enumerate(results):
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"\n{status} - {categories[i]}")
        if issues:
            for issue in issues:
                print(f"  • {issue}")
            total_issues += len(issues)

    print("\n" + "=" * 60)
    if total_issues == 0:
        print("✅ ALL SECURITY CHECKS PASSED")
        print("=" * 60)
        sys.exit(0)
    else:
        print(f"❌ FOUND {total_issues} SECURITY ISSUE(S)")
        print("=" * 60)
        print("\nPlease review and address the issues above.")
        sys.exit(1)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Security audit script for Semantic MCP Search"
    )
    parser.add_argument(
        "--skip-deps",
        action="store_true",
        help="Skip dependency vulnerability scan"
    )
    parser.add_argument(
        "--skip-secrets",
        action="store_true",
        help="Skip secret detection scan"
    )
    parser.add_argument(
        "--skip-lint",
        action="store_true",
        help="Skip code security linting"
    )
    parser.add_argument(
        "--skip-config",
        action="store_true",
        help="Skip configuration validation"
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip security tests"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick scan (skip slow checks: deps, tests)"
    )

    args = parser.parse_args()

    print("🔒 SEMANTIC MCP SEARCH - SECURITY AUDIT")
    print("=" * 60)

    results = []

    # Run checks
    if args.quick:
        args.skip_deps = True
        args.skip_tests = True

    if not args.skip_deps:
        results.append(check_dependencies())
    else:
        print("\n⏭️  Skipping dependency scan")

    if not args.skip_secrets:
        results.append(check_secrets())
    else:
        print("\n⏭️  Skipping secret detection")

    if not args.skip_lint:
        results.append(check_code_security())
    else:
        print("\n⏭️  Skipping security linting")

    if not args.skip_config:
        results.append(check_configuration())
    else:
        print("\n⏭️  Skipping configuration check")

    if not args.skip_tests:
        results.append(run_security_tests())
    else:
        print("\n⏭️  Skipping security tests")

    # Generate report
    if results:
        generate_report(results)
    else:
        print("\n⚠️  All checks skipped!")


if __name__ == "__main__":
    import subprocess
    main()
