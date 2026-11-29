"""API package: FastAPI routes, schemas, and app factory."""

from .main import app
from .routes import embi_router, health_router, valuation_router

__all__ = ["app", "valuation_router", "health_router", "embi_router"]
