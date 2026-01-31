"""
Sample code fixtures for testing semantic search functionality.

This module provides sample Python code of varying complexity for testing
the chunking, embedding, and search functionality.
"""

from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum


# =============================================================================
# Simple Functions (Unit Test Level)
# =============================================================================

def greet(name: str, greeting: str = "Hello") -> str:
    """
    Generate a greeting message.

    Args:
        name: The name to greet.
        greeting: The greeting word to use.

    Returns:
        A formatted greeting string.

    Examples:
        >>> greet("Alice")
        'Hello, Alice!'
        >>> greet("Bob", "Hi")
        'Hi, Bob!'
    """
    return f"{greeting}, {name}!"


def calculate_sum(numbers: List[int]) -> int:
    """
    Calculate the sum of a list of numbers.

    Args:
        numbers: List of integers to sum.

    Returns:
        The sum of all numbers.

    Raises:
        ValueError: If numbers is empty.
    """
    if not numbers:
        raise ValueError("Cannot sum empty list")
    return sum(numbers)


def validate_email(email: str) -> bool:
    """
    Validate an email address format.

    Simple validation using basic string operations.
    For production, use a proper email validation library.

    Args:
        email: Email address to validate.

    Returns:
        True if email appears valid, False otherwise.
    """
    if not email or "@" not in email:
        return False

    parts = email.split("@")
    if len(parts) != 2:
        return False

    local, domain = parts
    return len(local) > 0 and "." in domain


# =============================================================================
# Medium Complexity Classes (Integration Test Level)
# =============================================================================

class DataProcessor:
    """
    Process and transform data with validation.

    A medium-complexity class with multiple methods and error handling.
    """

    def __init__(self, max_size: int = 1000):
        """
        Initialize the data processor.

        Args:
            max_size: Maximum size for data collections.
        """
        self.max_size = max_size
        self.processed_count = 0
        self.errors: List[Dict[str, Any]] = []

    def process_items(self, items: List[str]) -> List[str]:
        """
        Process a list of string items.

        Args:
            items: List of strings to process.

        Returns:
            Processed list with transformations applied.

        Raises:
            ValueError: If items exceed max_size.
        """
        if len(items) > self.max_size:
            raise ValueError(f"Too many items: {len(items)} > {self.max_size}")

        try:
            processed = []
            for item in items:
                processed_item = self._process_single(item)
                if processed_item:
                    processed.append(processed_item)
                    self.processed_count += 1

            return processed

        except Exception as e:
            self.errors.append({
                "error": str(e),
                "items_count": len(items),
            })
            raise

    def _process_single(self, item: str) -> Optional[str]:
        """
        Process a single item.

        Args:
            item: String to process.

        Returns:
            Processed string or None if item should be filtered.
        """
        if not item or not item.strip():
            return None

        return item.strip().lower()

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get processing statistics.

        Returns:
            Dictionary with processing metrics.
        """
        return {
            "processed_count": self.processed_count,
            "error_count": len(self.errors),
            "max_size": self.max_size,
        }


# =============================================================================
# Complex Multi-Class System (E2E Test Level)
# =============================================================================

class UserRole(Enum):
    """User role enumeration."""
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"


@dataclass
class User:
    """
    User data model.

    Attributes:
        id: Unique user identifier.
        username: Username for login.
        email: User email address.
        role: User role in the system.
        active: Whether the account is active.
    """
    id: str
    username: str
    email: str
    role: UserRole
    active: bool = True


class UserRepository:
    """
    Repository for user persistence operations.

    Handles CRUD operations with caching support.
    """

    def __init__(self, cache_enabled: bool = True):
        """
        Initialize the repository.

        Args:
            cache_enabled: Whether to enable in-memory caching.
        """
        self._users: Dict[str, User] = {}
        self._cache: Dict[str, User] = {}
        self.cache_enabled = cache_enabled

    async def create(self, user: User) -> User:
        """
        Create a new user.

        Args:
            user: User object to create.

        Returns:
            Created user with assigned ID.

        Raises:
            ValueError: If user ID already exists.
        """
        if user.id in self._users:
            raise ValueError(f"User {user.id} already exists")

        self._users[user.id] = user

        if self.cache_enabled:
            self._cache[user.id] = user

        return user

    async def get_by_id(self, user_id: str) -> Optional[User]:
        """
        Retrieve a user by ID.

        Args:
            user_id: User identifier.

        Returns:
            User object or None if not found.
        """
        # Check cache first
        if self.cache_enabled and user_id in self._cache:
            return self._cache[user_id]

        user = self._users.get(user_id)

        if user and self.cache_enabled:
            self._cache[user_id] = user

        return user

    async def get_by_username(self, username: str) -> Optional[User]:
        """
        Retrieve a user by username.

        Args:
            username: Username to search for.

        Returns:
            User object or None if not found.
        """
        for user in self._users.values():
            if user.username == username:
                return user
        return None

    async def update(self, user_id: str, **updates) -> Optional[User]:
        """
        Update user fields.

        Args:
            user_id: User identifier.
            **updates: Field names and values to update.

        Returns:
            Updated user or None if not found.
        """
        user = await self.get_by_id(user_id)
        if not user:
            return None

        for field, value in updates.items():
            if hasattr(user, field):
                setattr(user, field, value)

        # Update cache
        if self.cache_enabled and user_id in self._cache:
            self._cache[user_id] = user

        return user

    async def delete(self, user_id: str) -> bool:
        """
        Delete a user.

        Args:
            user_id: User identifier.

        Returns:
            True if deleted, False if not found.
        """
        if user_id not in self._users:
            return False

        del self._users[user_id]

        if self.cache_enabled and user_id in self._cache:
            del self._cache[user_id]

        return True

    async def list_by_role(self, role: UserRole) -> List[User]:
        """
        List all users with a specific role.

        Args:
            role: Role to filter by.

        Returns:
            List of users with the specified role.
        """
        return [
            user for user in self._users.values()
            if user.role == role
        ]


class AuthenticationService:
    """
    Authentication and authorization service.

    Handles user authentication, token management, and authorization checks.
    """

    def __init__(self, user_repository: UserRepository):
        """
        Initialize authentication service.

        Args:
            user_repository: Repository for user data access.
        """
        self.user_repository = user_repository
        self._active_sessions: Dict[str, str] = {}  # token -> user_id

    async def authenticate(
        self,
        username: str,
        password: str
    ) -> Optional[str]:
        """
        Authenticate a user with username and password.

        Args:
            username: User's username.
            password: User's password (not validated in this mock).

        Returns:
            Authentication token if successful, None otherwise.
        """
        user = await self.user_repository.get_by_username(username)

        if not user or not user.active:
            return None

        # Generate mock token (in real system, use proper JWT)
        token = f"token_{user.id}_{hash(username)}"

        self._active_sessions[token] = user.id

        return token

    async def validate_token(self, token: str) -> Optional[User]:
        """
        Validate an authentication token.

        Args:
            token: Token string to validate.

        Returns:
            User object if token is valid, None otherwise.
        """
        user_id = self._active_sessions.get(token)

        if not user_id:
            return None

        return await self.user_repository.get_by_id(user_id)

    async def logout(self, token: str) -> bool:
        """
        Logout a user by invalidating their token.

        Args:
            token: Token to invalidate.

        Returns:
            True if token was valid and removed, False otherwise.
        """
        if token not in self._active_sessions:
            return False

        del self._active_sessions[token]
        return True

    async def authorize(
        self,
        token: str,
        required_role: UserRole
    ) -> bool:
        """
        Check if a token has authorization for a required role.

        Args:
            token: Authentication token.
            required_role: Minimum role required.

        Returns:
            True if authorized, False otherwise.
        """
        user = await self.validate_token(token)

        if not user:
            return False

        # Role hierarchy: ADMIN > USER > GUEST
        role_hierarchy = {
            UserRole.ADMIN: 3,
            UserRole.USER: 2,
            UserRole.GUEST: 1,
        }

        return role_hierarchy.get(user.role, 0) >= role_hierarchy.get(required_role, 0)


# =============================================================================
# Async Patterns and Error Handling
# =============================================================================

class APIError(Exception):
    """Base exception for API errors."""
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class NotFoundError(APIError):
    """Exception raised when resource is not found."""
    def __init__(self, resource_type: str, resource_id: str):
        message = f"{resource_type} with id '{resource_id}' not found"
        super().__init__(message, status_code=404)


class ValidationError(APIError):
    """Exception raised for validation errors."""
    def __init__(self, field: str, reason: str):
        message = f"Validation failed for field '{field}': {reason}"
        super().__init__(message, status_code=400)


async def fetch_user_data(user_id: str) -> Dict[str, Any]:
    """
    Fetch user data from an external API (mock).

    Args:
        user_id: User identifier to fetch.

    Returns:
        Dictionary with user data.

    Raises:
        NotFoundError: If user not found.
        APIError: For other API errors.
    """
    # Mock API call
    if user_id == "404":
        raise NotFoundError("User", user_id)

    if user_id == "500":
        raise APIError("Internal server error", status_code=500)

    return {
        "id": user_id,
        "name": f"User {user_id}",
        "email": f"user{user_id}@example.com",
    }


async def process_user_batch(user_ids: List[str]) -> List[Dict[str, Any]]:
    """
    Process multiple users concurrently with error handling.

    Args:
        user_ids: List of user IDs to process.

    Returns:
        List of user data dictionaries.
    """
    import asyncio

    results = []
    errors = []

    async def fetch_and_handle(user_id: str):
        try:
            data = await fetch_user_data(user_id)
            return data, None
        except APIError as e:
            return None, {"user_id": user_id, "error": str(e)}

    # Fetch all users concurrently
    tasks = [fetch_and_handle(uid) for uid in user_ids]
    outcomes = await asyncio.gather(*tasks)

    for data, error in outcomes:
        if error:
            errors.append(error)
        elif data:
            results.append(data)

    # Log errors but don't fail entire batch
    if errors:
        print(f"Encountered {len(errors)} errors during batch processing")

    return results


# =============================================================================
# Database Patterns (Mock)
# =============================================================================

class DatabaseConnection:
    """
    Mock database connection manager.

    Demonstrates connection pooling and transaction patterns.
    """

    def __init__(self, connection_string: str, pool_size: int = 5):
        """
        Initialize database connection.

        Args:
            connection_string: Database connection string.
            pool_size: Maximum connection pool size.
        """
        self.connection_string = connection_string
        self.pool_size = pool_size
        self._connections: List[Any] = []
        self._connected = False

    async def connect(self) -> None:
        """Establish database connection pool."""
        if self._connected:
            return

        # Mock connection establishment
        self._connections = [Mock() for _ in range(self.pool_size)]
        self._connected = True

    async def disconnect(self) -> None:
        """Close all database connections."""
        self._connections.clear()
        self._connected = False

    async def execute_query(self, query: str, params: Dict[str, Any] = None) -> List[Dict]:
        """
        Execute a database query.

        Args:
            query: SQL query string.
            params: Query parameters.

        Returns:
            List of result rows.

        Raises:
        ConnectionError: If not connected.
        """
        if not self._connected:
            raise ConnectionError("Database not connected")

        # Mock query execution
        return [{"id": 1, "data": "mock_result"}]

    async def execute_transaction(self, operations: List[Dict[str, Any]]) -> bool:
        """
        Execute multiple operations in a transaction.

        Args:
            operations: List of operation dictionaries.

        Returns:
            True if transaction committed, False if rolled back.
        """
        if not self._connected:
            raise ConnectionError("Database not connected")

        try:
            # Mock transaction
            for operation in operations:
                # Execute operation
                pass

            # Commit transaction
            return True

        except Exception as e:
            # Rollback transaction
            print(f"Transaction rolled back: {e}")
            return False


class Mock:
    """Mock database connection."""
    pass


# =============================================================================
# Export Test Helpers
# =============================================================================

def get_all_sample_functions() -> Dict[str, callable]:
    """
    Get all sample functions for testing.

    Returns:
        Dictionary mapping function names to function objects.
    """
    import sys
    import inspect

    current_module = sys.modules[__name__]
    functions = {}

    for name, obj in inspect.getmembers(current_module, inspect.isfunction):
        if not name.startswith("_"):
            functions[name] = obj

    return functions


def get_all_sample_classes() -> Dict[str, type]:
    """
    Get all sample classes for testing.

    Returns:
        Dictionary mapping class names to class objects.
    """
    import sys
    import inspect

    current_module = sys.modules[__name__]
    classes = {}

    for name, obj in inspect.getmembers(current_module, inspect.isclass):
        if not name.startswith("_") and obj.__module__ == __name__:
            classes[name] = obj

    return classes
