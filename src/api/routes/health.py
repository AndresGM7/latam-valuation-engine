"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from src.api.schemas import HealthResponse

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service liveness probe")
def health(request: Request) -> HealthResponse:
    return HealthResponse(status="ok", version=request.app.version, service="latam-valuation-engine")
