"""
Secret detection and management utilities.

Detects potential secrets (API keys, tokens, passwords) in input
and validates environment configuration.
"""

import os
import re
from pathlib import Path
from typing import Set


class SecretsScanner:
    """
    Scans text for potential secrets and sensitive information.

    Detects:
    - API keys (AWS, OpenAI, GitHub, etc.)
    - JWT tokens
    - Private keys
    - Database connection strings
    - Passwords in configuration

    Example:
        >>> scanner = SecretsScanner()
        >>> scanner.contains_secrets("API_KEY=sk-1234567890")
        True
        >>> scanner.scan_text("export AWS_SECRET_ACCESS_KEY=xxx")
        ['Potential AWS secret access key detected']
    """

    # Secret detection patterns (regex)
    PATTERNS = {
        "aws_access_key": r"AKIA[0-9A-Z]{16}",
        "aws_secret_key": r"(?i)aws[_-]?secret[_-]?(?:access[_-]?)?key\s*[:=]\s*[A-Za-z0-9/+=]{40}",
        "openai_api_key": r"sk-[a-zA-Z0-9]{48}",
        "github_token": r"(ghp|gho|ghu|ghs|ghr)_[a-zA-Z0-9]{36}",
        "gitlab_token": r"glpat-[a-zA-Z0-9\-_]{20,}",
        "jwt_token": r"eyJ[a-zA-Z0-9_-]*\.eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*",
        "private_key": r"-----BEGIN[A-Z\s]+PRIVATE KEY-----",
        "api_key_generic": r"(?i)api[_-]?key\s*[:=]\s*['\"]?[A-Za-z0-9\-_]{20,}['\"]?",
        "secret_token": r"(?i)secret[_-]?token\s*[:=]\s*['\"]?[A-Za-z0-9\-_]{20,}['\"]?",
        "password": r"(?i)password\s*[:=]\s*['\"]?[A-Za-z0-9\-_@!#$%^&*]{8,}['\"]?",
        "database_url": r"(?i)(mongodb|postgres|mysql|redis)://[^:]+:[^@]+@",
        "bearer_token": r"Bearer\s+[a-zA-Z0-9\-._~+/]+=*",
    }

    # Environment variable names that typically contain secrets
    SECRET_ENV_VARS = {
        "API_KEY",
        "API_SECRET",
        "SECRET_KEY",
        "ACCESS_KEY",
        "SECRET_ACCESS_KEY",
        "AUTH_TOKEN",
        "SESSION_SECRET",
        "DATABASE_URL",
        "REDIS_URL",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "OPENAI_API_KEY",
        "GITHUB_TOKEN",
        "GITHUB_API_KEY",
        "GITLAB_TOKEN",
        "SLACK_TOKEN",
        "SLACK_WEBHOOK",
        "JWT_SECRET",
        "ENCRYPTION_KEY",
        "PRIVATE_KEY",
        "PASSWORD",
    }

    def __init__(self, custom_patterns: dict[str, str] | None = None) -> None:
        """
        Initialize the secrets scanner.

        Args:
            custom_patterns: Additional regex patterns for secret detection.
                            Format: {name: pattern}
        """
        self.patterns = {**self.PATTERNS}
        if custom_patterns:
            self.patterns.update(custom_patterns)

        # Compile patterns for performance
        self.compiled_patterns = {
            name: re.compile(pattern, re.IGNORECASE | re.MULTILINE)
            for name, pattern in self.patterns.items()
        }

    def scan_text(self, text: str, context: str = "") -> list[str]:
        """
        Scan text for potential secrets.

        Args:
            text: Text to scan.
            context: Optional context for better error messages.

        Returns:
            List of detected secret descriptions.

        Example:
            >>> scanner.scan_text("API_KEY=sk-1234567890abcdef1234567890abcdef")
            ['Potential OpenAI API key detected']
        """
        findings = []

        for name, pattern in self.compiled_patterns.items():
            matches = pattern.findall(text)
            if matches:
                finding = f"Potential {name} detected"
                if context:
                    finding += f" in {context}"
                findings.append(finding)

        return findings

    def contains_secrets(self, text: str) -> bool:
        """
        Quick check if text contains any secrets.

        Args:
            text: Text to check.

        Returns:
            True if any secrets detected, False otherwise.

        Example:
            >>> scanner.contains_secrets("export API_KEY=sk-1234")
            True
        """
        return bool(self.scan_text(text))

    def scan_file(self, filepath: str | Path) -> list[str]:
        """
        Scan a file for potential secrets.

        Args:
            filepath: Path to file to scan.

        Returns:
            List of detected secrets.

        Raises:
            IOError: If file cannot be read.
        """
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            return self.scan_text(content, context=f"file {filepath}")
        except Exception as e:
            raise IOError(f"Failed to scan file {filepath}: {e}") from e

    def scan_environment(self) -> list[str]:
        """
        Scan environment variables for exposed secrets.

        Returns:
            List of secrets found in environment.

        Note:
            This is for security auditing only. Never log actual values.
        """
        findings = []

        for key, value in os.environ.items():
            # Check if key name suggests it contains a secret
            if key.upper() in self.SECRET_ENV_VARS:
                findings.append(f"Secret environment variable: {key}")

            # Check if value looks like a secret
            if self.contains_secrets(value):
                findings.append(f"Potential secret in environment variable: {key}")

        return findings

    def validate_env_file(self, env_file: str | Path) -> tuple[bool, list[str]]:
        """
        Validate an .env file for potential secrets.

        Args:
            env_file: Path to .env file.

        Returns:
            Tuple of (is_safe, list_of_issues).

        Example:
            >>> is_safe, issues = scanner.validate_env_file(".env")
            >>> if not is_safe:
            ...     print("Issues found:", issues)
        """
        try:
            findings = self.scan_file(env_file)

            # Check for example/specific placeholder values
            with open(env_file, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            placeholder_patterns = [
                r"your[_-]?[_a-z]+[_-]?here",
                r"\<[_A-Z]+\>",
                r"change[_-]?me",
                r"example[_-]?[_a-z]+",
            ]

            for pattern in placeholder_patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    # Placeholder found - this is good
                    continue

            # If we found actual secrets (not placeholders), it's unsafe
            is_safe = len(findings) == 0
            return is_safe, findings

        except Exception as e:
            return False, [f"Failed to validate .env file: {e}"]


# Convenience functions

def is_safe_environment(env_file: str | Path = ".env") -> bool:
    """
    Check if .env file is safe (contains no real secrets).

    Args:
        env_file: Path to .env file.

    Returns:
        True if .env appears safe (placeholders only), False if secrets detected.

    Example:
        >>> if not is_safe_environment():
        ...     print("WARNING: Real secrets detected in .env!")
    """
    scanner = SecretsScanner()
    is_safe, issues = scanner.validate_env_file(env_file)

    if not is_safe:
        # Log security event (without actual values)
        for issue in issues:
            print(f"Security Alert: {issue}")

    return is_safe


def check_log_for_secrets(log_message: str) -> tuple[bool, str]:
    """
    Check if a log message contains secrets before logging.

    Args:
        log_message: Message to check.

    Returns:
        Tuple of (is_safe, sanitized_message).

    Example:
        >>> is_safe, clean = check_log_for_secrets("Connected with API_KEY=sk-1234")
        >>> if not is_safe:
        ...     print("WARNING: Attempted to log secret!")
        False
        'Connected with API_KEY=<REDACTED>'
    """
    scanner = SecretsScanner()

    if scanner.contains_secrets(log_message):
        # Redact secrets
        sanitized = log_message
        for name, pattern in scanner.compiled_patterns.items():
            sanitized = pattern.sub(f"<REDACTED {name}>", sanitized)
        return False, sanitized

    return True, log_message
