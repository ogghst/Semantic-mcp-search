"""
FastAPI endpoints for health checks and metrics.

Provides:
- /health - Liveness probe endpoint
- /ready - Readiness probe endpoint
- /metrics - Prometheus metrics endpoint
"""

from fastapi import APIRouter, Response, status
from typing import Dict, Any

from .health import get_health_checker
from .metrics import get_metrics_collector


router = APIRouter(prefix="/__monitoring", tags=["monitoring"])


@router.get("/health", response_model=Dict[str, Any])
async def health_check():
    """Liveness probe - checks if the service is alive.

    Returns basic liveness status. This endpoint should return quickly
    and should not perform expensive checks.

    Returns:
        Dict with status and timestamp
    """
    checker = get_health_checker()
    return await checker.check_liveness()


@router.get("/ready", response_model=Dict[str, Any])
async def readiness_check():
    """Readiness probe - checks if the service is ready to handle requests.

    Performs all registered health checks and returns detailed status.
    This endpoint can take longer to execute as it checks dependencies.

    Returns:
        Dict with overall readiness status and component details
    """
    checker = get_health_checker()
    result = await checker.check_readiness()

    # Return appropriate HTTP status
    http_status = status.HTTP_200_OK if result["ready"] else status.HTTP_503_SERVICE_UNAVAILABLE

    return Response(
        content=str(result),
        status_code=http_status,
        media_type="application/json"
    )


@router.get("/health/{component}", response_model=Dict[str, Any])
async def component_health_check(component: str):
    """Check health of a specific component.

    Args:
        component: Component name to check

    Returns:
        Dict with component health status
    """
    checker = get_health_checker()
    result = await checker.check_component(component)

    # Return appropriate HTTP status
    http_status = status.HTTP_200_OK if result.get("status") == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE

    return Response(
        content=str(result),
        status_code=http_status,
        media_type="application/json"
    )


@router.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint.

    Returns all registered metrics in Prometheus text format.

    Returns:
        Prometheus-formatted metrics
    """
    collector = get_metrics_collector()
    metrics_text = collector.export_prometheus()

    return Response(
        content=metrics_text,
        media_type="text/plain; version=0.0.4; charset=utf-8"
    )


@router.get("/status")
async def status():
    """Extended status endpoint with metrics summary.

    Returns both health status and a summary of metrics.

    Returns:
        Dict with health status and metrics summary
    """
    checker = get_health_checker()
    collector = get_metrics_collector()

    health_result = await checker.check_readiness()
    metrics_summary = collector.get_metric_summary()

    return {
        "health": health_result,
        "metrics": metrics_summary,
    }
