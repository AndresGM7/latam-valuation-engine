"""Canvas routes: evaluate a business-model questionnaire, list the country packs."""

from __future__ import annotations

import math

from fastapi import APIRouter, HTTPException, Query

from src.core.canvas.analysis import evaluate
from src.core.canvas.country import list_country_packs, load_country_pack
from src.core.canvas.questionnaire import Questionnaire
from src.core.valuation.cases import load_sources
from src.core.valuation.industry_betas import list_industries

router = APIRouter(prefix="/api/v1/canvas", tags=["canvas"])


def _finite(value: object) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(_finite(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(_finite(v) for v in value)
    return True


@router.post("/plan", summary="Evaluate a business-model questionnaire")
def plan(
    questionnaire: Questionnaire,
    # About a millisecond per simulated case: the cap keeps one request to a few seconds.
    iterations: int = Query(2000, ge=0, le=5000, description="Simulated cases; 0 skips the simulation"),
    seed: int = Query(0, ge=0, description="Seed of the simulation; the same seed gives the same result"),
) -> dict:
    """Turn the answers into a financial plan and report what it says.

    Amounts are in the local currency of `country`, nominal. The response holds
    the central case year by year, the simulated range of the net present value,
    a sensitivity table, checks against outside references and the ledger of the
    country parameters used with their sources. It is an estimate built on the
    user's assumptions, not an appraisal: see `disclaimer` in the response.
    """
    try:
        result = evaluate(questionnaire, iterations=iterations, seed=seed).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ArithmeticError as exc:
        raise HTTPException(status_code=422, detail="the answers are too large to compute") from exc
    if not _finite(result):
        raise HTTPException(status_code=422, detail="the answers give a result that is not a finite number")
    return result


@router.get("/industries", summary="Industry names accepted by the reference checks")
def industries() -> list[str]:
    """Damodaran industry names: one of them in `industry` enables the market-return and margin checks."""
    return list_industries()


@router.get("/countries", summary="Countries with default parameters")
def countries() -> list[dict]:
    packs = [load_country_pack(code) for code in list_country_packs()]
    return [{"country": p.country, "name": p.name, "currency": p.currency, "reviewed": str(p.reviewed)} for p in packs]


@router.get("/countries/{country}", summary="Default parameters of one country, with their sources")
def country(country: str) -> dict:
    if country.upper() not in list_country_packs():
        raise HTTPException(status_code=404, detail=f"no country pack for {country.upper()}")
    pack = load_country_pack(country.upper())
    sources = load_sources()
    data = {}
    for name, datum in pack.data().items():
        source = sources[datum.source] if datum.source else None
        data[name] = {
            **datum.model_dump(mode="json", exclude_none=True),
            **({"source_title": source.title, "source_url": source.url} if source else {}),
        }
    return {
        "country": pack.country, "name": pack.name, "currency": pack.currency,
        "reviewed": str(pack.reviewed), "notes": pack.notes, "data": data,
    }
