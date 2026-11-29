"""Endpoints for the EMBI Latam historical dataset."""

from __future__ import annotations

import logging
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Path, Query

from src.api.schemas import EMBIResponse
from src.core.macro.embi import EMBIDataset, load_embi

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/valuation", tags=["embi"])

_DATASET_UNAVAILABLE = (
    "EMBI dataset is not configured on this server. The data is not distributed "
    "with the project; see data/macro/EMBI_LATAM_README.md."
)


def _dataset_or_503() -> EMBIDataset:
    try:
        return load_embi()
    except FileNotFoundError as exc:
        logger.warning("EMBI dataset unavailable: %s", exc)
        raise HTTPException(status_code=503, detail=_DATASET_UNAVAILABLE) from exc


@router.get("/embi/{country}", response_model=EMBIResponse)
def get_embi(
    country: str = Path(..., description="Country name as in dataset (e.g. Colombia, Argentina)"),
    window_days: int = Query(30, ge=1, le=365, description="Moving average window"),
):
    """Return the latest EMBI reading + N-day moving average for a Latam country.

    Data source: a user-supplied copy of the J.P. Morgan EMBI spreads republished by
    BCRD (Banco Central de la República Dominicana). The file is not distributed with
    this repository; without it this endpoint answers 503.
    See: data/macro/EMBI_LATAM_README.md
    """
    ds = _dataset_or_503()
    latest = ds.latest(country)
    if latest is None:
        raise HTTPException(
            status_code=404,
            detail=f"Country {country!r} not found. Available: {ds.countries}",
        )
    ma = ds.moving_average(country, window_days=window_days)
    return EMBIResponse(
        country=country,
        as_of=latest.as_of,
        latest_spread_pct=latest.spread_pct,
        window_days=window_days,
        moving_average_spread_pct=ma.spread_pct if ma else None,
        std_window_pct=ma.std_30d_pct if ma else None,
        dataset_latest_date=ds.latest_date,
        source="BCRD EMBI Global Diversified Subindices (daily)",
    )


@router.get("/embi")
def list_countries():
    """List all available Latam countries in the EMBI dataset."""
    ds = _dataset_or_503()
    return {
        "countries": ds.countries,
        "dataset_latest_date": ds.latest_date,
        "source": "BCRD EMBI Global Diversified Subindices",
    }
