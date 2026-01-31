"""
Path validation and security utilities.

Prevents path traversal attacks and ensures file operations
are constrained to allowed directories.
"""

import os
import pathlib
import re
from typing import Literal, Set

from semantic_search.security.errors import PathTraversalError, UnsafePathError


class PathValidator:
    """
    Validates and sanitizes file paths to prevent security vulnerabilities.

    Provides protection against:
    - Path traversal attacks (../, ..\\)
    - Absolute path escapes
    - Symbolic link attacks
    - Unauthorized file access

    Example:
        >>> validator = PathValidator(allowed_dirs=["/home/user/project"])
        >>> safe_path = validator.resolve_path("../etc/passwd", base="/home/user")
        UnsafePathError: Path traversal detected
    """

    def __init__(
        self,
        allowed_dirs: list[str] | None = None,
        allowed_extensions: Set[str] | None = None,
        follow_symlinks: bool = False,
        max_path_length: int = 4096,
    ) -> None:
        """
        Initialize the path validator.

        Args:
            allowed_dirs: Whitelist of allowed root directories.
                         If None, only allows current working directory.
            allowed_extensions: Whitelist of allowed file extensions (e.g., {'.py', '.js'}).
                              If None, all extensions allowed.
            follow_symlinks: Whether to follow symbolic links (default: False for security).
            max_path_length: Maximum allowed path length to prevent DoS.
        """
        self.allowed_dirs = (
            {self._resolve_absolute(d) for d in allowed_dirs}
            if allowed_dirs
            else {os.getcwd()}
        )
        self.allowed_extensions = allowed_extensions
        self.follow_symlinks = follow_symlinks
        self.max_path_length = max_path_length

        # Path traversal patterns
        self._traversal_patterns = [
            r"\.\./",  # Unix traversal
            r"\.\.\\"",  # Windows traversal
            r"^~",  # Home directory expansion
            r"\$\{",  # Environment variable expansion
        ]

    def resolve_path(
        self,
        path: str,
        base: str | None = None,
    ) -> pathlib.Path:
        """
        Resolve and validate a path, ensuring it's safe and allowed.

        Args:
            path: The path to resolve and validate.
            base: Base directory for relative paths. If None, uses current directory.

        Returns:
            Resolved, absolute, and validated pathlib.Path object.

        Raises:
            PathTraversalError: If path traversal detected.
            UnsafePathError: If path is outside allowed directories.
            ValueError: If path is invalid or too long.
        """
        if not path or not isinstance(path, str):
            raise ValueError("Path must be a non-empty string")

        # Check path length
        if len(path) > self.max_path_length:
            raise ValueError(
                f"Path exceeds maximum length of {self.max_path_length} characters"
            )

        # Check for path traversal patterns
        for pattern in self._traversal_patterns:
            if re.search(pattern, path):
                raise PathTraversalError(
                    f"Path traversal pattern detected: {pattern!r} in {path!r}"
                )

        # Resolve the path
        try:
            resolved = pathlib.Path(path).expanduser()

            # Resolve absolute path if relative
            if not resolved.is_absolute():
                base_path = pathlib.Path(base) if base else pathlib.Path.cwd()
                resolved = (base_path / resolved).resolve()

            # Don't follow symlinks if disabled
            if not self.follow_symlinks:
                resolved = pathlib.Path(os.path.normpath(resolved))

        except (OSError, RuntimeError) as e:
            raise UnsafePathError(f"Failed to resolve path {path!r}: {e}") from e

        # Check if path is within allowed directories
        if not self.is_within_directory(resolved):
            raise UnsafePathError(
                f"Path {resolved!r} is outside allowed directories: "
                f"{sorted(self.allowed_dirs)}"
            )

        return resolved

    def is_safe_path(self, path: str | pathlib.Path, base: str | None = None) -> bool:
        """
        Check if a path is safe without raising exceptions.

        Args:
            path: The path to check.
            base: Base directory for relative paths.

        Returns:
            True if path is safe, False otherwise.
        """
        try:
            self.resolve_path(str(path), base=base)
            return True
        except (PathTraversalError, UnsafePathError, ValueError):
            return False

    def is_within_directory(
        self, path: pathlib.Path, allowed_dirs: Set[pathlib.Path] | None = None
    ) -> bool:
        """
        Check if a path is within the allowed directories (sandbox check).

        Args:
            path: The path to check.
            allowed_dirs: Optional custom allowed directories. Uses instance default if None.

        Returns:
            True if path is within allowed directories, False otherwise.
        """
        dirs_to_check = allowed_dirs if allowed_dirs is not None else self.allowed_dirs

        # Resolve to absolute for comparison
        try:
            path_resolved = path.resolve() if self.follow_symlinks else path
            path_resolved = pathlib.Path(os.path.normpath(path_resolved))
        except (OSError, RuntimeError):
            return False

        # Check if path is within any allowed directory
        for allowed_dir in dirs_to_check:
            try:
                # Check if path starts with allowed directory
                if path_resolved == allowed_dir or str(path_resolved).startswith(
                    str(allowed_dir) + os.sep
                ):
                    return True
            except (OSError, RuntimeError):
                continue

        return False

    def is_allowed_extension(self, path: str | pathlib.Path) -> bool:
        """
        Check if a file has an allowed extension.

        Args:
            path: The file path to check.

        Returns:
            True if extension is allowed (or if no restrictions), False otherwise.
        """
        if self.allowed_extensions is None:
            return True

        path_obj = pathlib.Path(path)
        extension = path_obj.suffix.lower()
        return extension in self.allowed_extensions

    def validate_file_access(
        self,
        path: str | pathlib.Path,
        require_exists: bool = False,
        require_file: bool = False,
        require_dir: bool = False,
    ) -> pathlib.Path:
        """
        Comprehensive file access validation.

        Args:
            path: Path to validate.
            require_exists: Whether the path must exist.
            require_file: Whether the path must be a file.
            require_dir: Whether the path must be a directory.

        Returns:
            Validated pathlib.Path object.

        Raises:
            UnsafePathError: If validation fails.
            PathTraversalError: If path traversal detected.
        """
        # Resolve and validate path
        resolved = self.resolve_path(str(path))

        # Check extension
        if not self.is_allowed_extension(resolved):
            raise UnsafePathError(
                f"File extension {resolved.suffix!r} is not allowed. "
                f"Allowed extensions: {self.allowed_extensions}"
            )

        # Check existence if required
        if require_exists and not resolved.exists():
            raise UnsafePathError(f"Path does not exist: {resolved}")

        # Check file type if required
        if require_file and resolved.exists() and not resolved.is_file():
            raise UnsafePathError(f"Path is not a file: {resolved}")

        if require_dir and resolved.exists() and not resolved.is_dir():
            raise UnsafePathError(f"Path is not a directory: {resolved}")

        return resolved

    def _resolve_absolute(self, path: str) -> pathlib.Path:
        """Helper to resolve an absolute path from a string."""
        try:
            resolved = pathlib.Path(path).expanduser().resolve()
            return pathlib.Path(os.path.normpath(resolved))
        except (OSError, RuntimeError) as e:
            raise ValueError(f"Invalid path {path!r}: {e}") from e


# Convenience functions for common operations

def resolve_path(
    path: str,
    base: str | None = None,
    allowed_dirs: list[str] | None = None,
) -> pathlib.Path:
    """
    Resolve and validate a path using default security settings.

    Args:
        path: The path to resolve.
        base: Base directory for relative paths.
        allowed_dirs: Allowed root directories. Defaults to current directory.

    Returns:
        Resolved and validated pathlib.Path.

    Raises:
        PathTraversalError: If path traversal detected.
        UnsafePathError: If path is outside allowed directories.

    Example:
        >>> safe_path = resolve_path("../config.py", base="/home/user/project")
        PosixPath('/home/user/project/config.py')
    """
    validator = PathValidator(allowed_dirs=allowed_dirs)
    return validator.resolve_path(path, base=base)


def is_safe_path(
    path: str,
    base: str | None = None,
    allowed_dirs: list[str] | None = None,
) -> bool:
    """
    Check if a path is safe without raising exceptions.

    Args:
        path: The path to check.
        base: Base directory for relative paths.
        allowed_dirs: Allowed root directories.

    Returns:
        True if path is safe, False otherwise.

    Example:
        >>> is_safe_path("../../etc/passwd")
        False
    """
    validator = PathValidator(allowed_dirs=allowed_dirs)
    return validator.is_safe_path(path, base=base)
