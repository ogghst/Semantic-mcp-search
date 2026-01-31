"""
Health check system for MCP server and dependencies.

Provides:
- /health endpoint - simple liveness probe
- /ready endpoint - readiness probe
- Component status checks
- Dependency health (vector store, embeddings)
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..config import get_settings
from .logger import get_logger
from .metrics import get_metrics_collector


class HealthStatus(str, Enum):
    """Health check status levels."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Result of a health check."""

    status: HealthStatus
    component: str
    message: str
    timestamp: datetime
    details: Optional[Dict[str, Any]] = None
    response_time_ms: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "status": self.status.value,
            "component": self.component,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details or {},
            "response_time_ms": self.response_time_ms,
        }


class HealthCheck:
    """Base class for health checks."""

    def __init__(self, name: str, description: str = ""):
        """Initialize health check.

        Args:
            name: Check name
            description: Check description
        """
        self.name = name
        self.description = description
        self.logger = get_logger("health")

    async def check(self) -> HealthCheckResult:
        """Perform health check.

        Returns:
            HealthCheckResult with status
        """
        raise NotImplementedError


class DatabaseHealthCheck(HealthCheck):
    """Health check for database connections."""

    def __init__(self, name: str, connection_checker: Callable):
        """Initialize database health check.

        Args:
            name: Database name
            connection_checker: Async function that tests connection
        """
        super().__init__(name, f"Check {name} database connectivity")
        self.connection_checker = connection_checker

    async def check(self) -> HealthCheckResult:
        """Check database connectivity."""
        start_time = datetime.utcnow()

        try:
            # Attempt connection
            await asyncio.wait_for(self.connection_checker(), timeout=5.0)

            response_time = (datetime.utcnow() - start_time).total_seconds() * 1000

            return HealthCheckResult(
                status=HealthStatus.HEALTHY,
                component=self.name,
                message=f"{self.name} database is accessible",
                timestamp=datetime.utcnow(),
                response_time_ms=round(response_time, 2),
            )

        except asyncio.TimeoutError:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"{self.name} database connection timed out",
                timestamp=datetime.utcnow(),
                response_time_ms=5000.0,
            )

        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"{self.name} database error: {str(e)}",
                timestamp=datetime.utcnow(),
            )


class FileSystemHealthCheck(HealthCheck):
    """Health check for filesystem accessibility."""

    def __init__(self, path: Path, description: str = ""):
        """Initialize filesystem health check.

        Args:
            path: Path to check
            description: Check description
        """
        super().__init__(f"filesystem_{path.name}", description)
        self.path = path

    async def check(self) -> HealthCheckResult:
        """Check filesystem accessibility."""
        start_time = datetime.utcnow()

        try:
            # Check if path exists and is accessible
            if not self.path.exists():
                return HealthCheckResult(
                    status=HealthStatus.UNHEALTHY,
                    component=self.name,
                    message=f"Path does not exist: {self.path}",
                    timestamp=datetime.utcnow(),
                )

            # Test write permissions if directory
            if self.path.is_dir():
                test_file = self.path / ".health_check"
                test_file.touch()
                test_file.unlink()

            response_time = (datetime.utcnow() - start_time).total_seconds() * 1000

            return HealthCheckResult(
                status=HealthStatus.HEALTHY,
                component=self.name,
                message=f"Filesystem is accessible: {self.path}",
                timestamp=datetime.utcnow(),
                response_time_ms=round(response_time, 2),
                details={"path": str(self.path), "type": "directory" if self.path.is_dir() else "file"},
            )

        except PermissionError:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"Permission denied: {self.path}",
                timestamp=datetime.utcnow(),
            )

        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"Filesystem error: {str(e)}",
                timestamp=datetime.utcnow(),
            )


class MemoryHealthCheck(HealthCheck):
    """Health check for memory usage."""

    def __init__(self, threshold_mb: float = 1000.0):
        """Initialize memory health check.

        Args:
            threshold_mb: Memory threshold in MB for degraded status
        """
        super().__init__("memory", "Check memory usage")
        self.threshold_mb = threshold_mb

    async def check(self) -> HealthCheckResult:
        """Check memory usage."""
        try:
            import psutil

            process = psutil.Process()
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024

            # Determine status based on threshold
            if memory_mb > self.threshold_mb * 2:
                status = HealthStatus.UNHEALTHY
                message = f"Memory usage critically high: {memory_mb:.2f} MB"
            elif memory_mb > self.threshold_mb:
                status = HealthStatus.DEGRADED
                message = f"Memory usage elevated: {memory_mb:.2f} MB"
            else:
                status = HealthStatus.HEALTHY
                message = f"Memory usage normal: {memory_mb:.2f} MB"

            return HealthCheckResult(
                status=status,
                component=self.name,
                message=message,
                timestamp=datetime.utcnow(),
                details={
                    "rss_mb": round(memory_mb, 2),
                    "threshold_mb": self.threshold_mb,
                },
            )

        except ImportError:
            return HealthCheckResult(
                status=HealthStatus.UNKNOWN,
                component=self.name,
                message="psutil not installed, cannot check memory",
                timestamp=datetime.utcnow(),
            )

        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.UNKNOWN,
                component=self.name,
                message=f"Memory check error: {str(e)}",
                timestamp=datetime.utcnow(),
            )


class ComponentHealthCheck(HealthCheck):
    """Health check for application components."""

    def __init__(
        self,
        name: str,
        check_function: Callable,
        description: str = "",
    ):
        """Initialize component health check.

        Args:
            name: Component name
            check_function: Function that returns True if healthy
            description: Check description
        """
        super().__init__(name, description)
        self.check_function = check_function

    async def check(self) -> HealthCheckResult:
        """Check component health."""
        start_time = datetime.utcnow()

        try:
            # Run check function
            if asyncio.iscoroutinefunction(self.check_function):
                result = await asyncio.wait_for(self.check_function(), timeout=5.0)
            else:
                result = self.check_function()

            response_time = (datetime.utcnow() - start_time).total_seconds() * 1000

            if result:
                return HealthCheckResult(
                    status=HealthStatus.HEALTHY,
                    component=self.name,
                    message=f"{self.name} is healthy",
                    timestamp=datetime.utcnow(),
                    response_time_ms=round(response_time, 2),
                )
            else:
                return HealthCheckResult(
                    status=HealthStatus.UNHEALTHY,
                    component=self.name,
                    message=f"{self.name} check failed",
                    timestamp=datetime.utcnow(),
                    response_time_ms=round(response_time, 2),
                )

        except asyncio.TimeoutError:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"{self.name} check timed out",
                timestamp=datetime.utcnow(),
                response_time_ms=5000.0,
            )

        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                component=self.name,
                message=f"{self.name} error: {str(e)}",
                timestamp=datetime.utcnow(),
            )


class HealthChecker:
    """Centralized health checking system."""

    def __init__(self):
        """Initialize health checker."""
        self.checks: Dict[str, HealthCheck] = {}
        self.logger = get_logger("health")
        self.metrics = get_metrics_collector()

    def register(self, check: HealthCheck) -> None:
        """Register a health check.

        Args:
            check: HealthCheck instance
        """
        self.checks[check.name] = check
        self.logger.info(f"Registered health check: {check.name}")

    def unregister(self, name: str) -> None:
        """Unregister a health check.

        Args:
            name: Check name
        """
        if name in self.checks:
            del self.checks[name]
            self.logger.info(f"Unregistered health check: {name}")

    async def check_liveness(self) -> Dict[str, Any]:
        """Check if the service is alive (simple liveness probe).

        Returns:
            Liveness status
        """
        return {
            "status": "alive",
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def check_readiness(self) -> Dict[str, Any]:
        """Check if the service is ready to handle requests.

        Returns:
            Readiness status with component details
        """
        results = []

        # Run all health checks concurrently
        if self.checks:
            tasks = [check.check() for check in self.checks.values()]
            check_results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in check_results:
                if isinstance(result, Exception):
                    results.append(
                        HealthCheckResult(
                            status=HealthStatus.UNKNOWN,
                            component="unknown",
                            message=str(result),
                            timestamp=datetime.utcnow(),
                        ).to_dict()
                    )
                else:
                    results.append(result.to_dict())

        # Determine overall status
        if not results:
            overall_status = HealthStatus.HEALTHY
        elif any(r["status"] == HealthStatus.UNHEALTHY for r in results):
            overall_status = HealthStatus.UNHEALTHY
        elif any(r["status"] == HealthStatus.DEGRADED for r in results):
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY

        # Update metrics
        is_ready = overall_status != HealthStatus.UNHEALTHY
        self.metrics.gauge("service_ready").set(1.0 if is_ready else 0.0)

        return {
            "status": overall_status.value,
            "ready": is_ready,
            "timestamp": datetime.utcnow().isoformat(),
            "checks": results,
        }

    async def check_component(self, name: str) -> Dict[str, Any]:
        """Check a specific component.

        Args:
            name: Component name

        Returns:
            Component health status
        """
        if name not in self.checks:
            return {
                "status": HealthStatus.UNKNOWN.value,
                "component": name,
                "message": f"Health check not found: {name}",
                "timestamp": datetime.utcnow().isoformat(),
            }

        result = await self.checks[name].check()
        return result.to_dict()

    def list_checks(self) -> List[str]:
        """List all registered health checks.

        Returns:
            List of check names
        """
        return list(self.checks.keys())


# Global health checker instance
_health_checker: Optional[HealthChecker] = None


def get_health_checker() -> HealthChecker:
    """Get global health checker instance.

    Returns:
        HealthChecker instance
    """
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
    return _health_checker


async def setup_default_health_checks():
    """Setup default health checks based on configuration."""
    checker = get_health_checker()
    settings = get_settings()

    # Vector store filesystem check
    vector_store_path = Path(settings.vectorstore.path)
    checker.register(FileSystemHealthCheck(
        vector_store_path,
        "Vector store storage accessibility"
    ))

    # Codebase path check
    codebase_path = Path(settings.paths.codebase_path)
    checker.register(FileSystemHealthCheck(
        codebase_path,
        "Codebase path accessibility"
    ))

    # Logs directory check
    logs_path = Path(settings.paths.logs_dir)
    checker.register(FileSystemHealthCheck(
        logs_path,
        "Logs directory accessibility"
    ))

    # Memory check
    checker.register(MemoryHealthCheck(threshold_mb=1000.0))

    # Note: Database and embedding service checks should be registered
    # by their respective initialization code

    get_logger("health").info("Default health checks registered")
