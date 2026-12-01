"""Company cases defined as structured, sourced data.

A case file (`data/cases/<case_id>.yaml`) lists every input of a valuation
scenario. Each input is one of:

- ``fact``: a figure taken from a cited source. It must name the source (an
  entry of `data/sources/sources.yaml`), a locator inside it (XBRL concept,
  page, cell) and the date it refers to.
- ``assumption``: a scenario parameter chosen by the author. It must carry a
  note saying so. It is never presented as a fact or as a result.
- ``unverified_reference``: a third-party figure whose primary document has not
  been located. It is carried for context only and never enters a calculation.

`evaluate_case` turns the inputs into a WACC, a free-cash-flow projection and a
DCF value per share. Everything it returns is a model output for that scenario,
not a forecast and not a measure of accuracy.

Dates: `price_date` is the date of the share price. `information_as_of` is the
date by which every figure used had been published. When it is later than the
price date the case is retrospective: it could not have been produced on the
price date.

Equity bridge: enterprise value - net debt - non-controlling interests (when
that optional input is given).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from .dcf_extensions import DCFResult, dcf_valuation
from .wacc import Country, WACCInputs, WACCResult, compute_wacc, convert_rate_between_currencies

_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_SOURCES_FILE = _DATA_DIR / "sources" / "sources.yaml"
_CASES_DIR = _DATA_DIR / "cases"

REQUIRED_INPUTS = (
    "revenue_base",
    "revenue_growth_pct",
    "ebitda_margin_pct",
    "da_pct_of_revenue",
    "capex_annual",
    "wc_pct_of_revenue_change",
    "tax_rate_pct",
    "terminal_growth_pct",
    "total_debt",
    "cash",
    "shares_outstanding_m",
    "price_per_share",
    "risk_free_rate_pct",
    "beta_unlevered",
    "sovereign_default_spread_pct",
)
PATH_INPUTS = {
    "A": ("equity_risk_premium_pct",),
    "B": ("mature_erp_pct", "country_risk_premium_pct"),
}
INFLATION_INPUTS = ("inflation_rate_currency_pct", "inflation_case_currency_pct")
OPTIONAL_INPUTS = (*INFLATION_INPUTS, "non_controlling_interests")
# Amounts that must be in the case currency, natively or through a declared conversion.
MONETARY_INPUTS = (
    "revenue_base", "capex_annual", "total_debt", "cash", "price_per_share", "non_controlling_interests",
)
HORIZON_YEARS = 5


class Source(BaseModel):
    """One citable source."""

    model_config = ConfigDict(extra="forbid")

    title: str
    publisher: str
    url: str
    identifier: str | None = None
    published: str | None = None
    retrieved: date
    redistribution: str
    how_to_obtain: str | None = None


class Datum(BaseModel):
    """One input value with its provenance."""

    model_config = ConfigDict(extra="forbid")

    value: float
    unit: str
    kind: Literal["fact", "assumption", "unverified_reference"]
    source: str | None = None
    locator: str | None = None
    as_of: date | None = None
    note: str | None = None
    divide_by: str | None = None
    status: Literal["verified", "pending"] = "verified"

    @model_validator(mode="after")
    def _provenance_matches_kind(self) -> Datum:
        if self.kind == "fact" and not (self.source and self.locator and self.as_of):
            raise ValueError("a fact needs `source`, `locator` and `as_of`")
        if self.kind == "assumption" and not self.note:
            raise ValueError("an assumption needs a `note` stating who chose it and why")
        if self.kind == "unverified_reference" and not self.note:
            raise ValueError("an unverified reference needs a `note` with its attribution")
        if self.status == "pending" and not self.note:
            raise ValueError("a pending datum needs a `note` saying what is left to verify")
        return self


class Case(BaseModel):
    """A valuation scenario for one company."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    company: str
    country: Country
    sector: str
    price_date: date
    information_as_of: date
    currency: str
    unit: str
    price_basis: Literal["nominal", "real"]
    share_unit: str
    wacc_path: Literal["A", "B"]
    accepted_pending_inputs: list[str] = []
    inputs: dict[str, Datum]
    context: dict[str, Datum] = {}
    references: dict[str, Datum] = {}

    @model_validator(mode="after")
    def _check_structure(self) -> Case:
        missing = [n for n in (*REQUIRED_INPUTS, *PATH_INPUTS[self.wacc_path]) if n not in self.inputs]
        if missing:
            raise ValueError(f"case {self.case_id!r} lacks inputs: {missing}")
        read = {*REQUIRED_INPUTS, *PATH_INPUTS[self.wacc_path], *OPTIONAL_INPUTS}
        divisors = {d.divide_by for n, d in self.inputs.items() if n in read and d.divide_by is not None}
        consumed = read | divisors
        unused = sorted(set(self.inputs) - consumed)
        if unused:
            raise ValueError(
                f"case {self.case_id!r} declares inputs the calculation does not use: {unused}. "
                "Move informational figures to `context`."
            )
        for name, datum in self.inputs.items():
            if datum.kind == "unverified_reference":
                raise ValueError(f"input {name!r}: an unverified reference cannot enter a calculation")
            if datum.divide_by is not None and datum.divide_by not in self.inputs:
                raise ValueError(f"input {name!r}: divisor {datum.divide_by!r} is not an input")
            if datum.divide_by == name or (name in divisors and datum.divide_by is not None):
                raise ValueError(f"input {name!r}: a divisor cannot itself be converted")
            if name in MONETARY_INPUTS and datum.divide_by is None and not datum.unit.startswith(self.currency):
                raise ValueError(
                    f"input {name!r} is in {datum.unit!r}, not in {self.currency}; "
                    "declare its conversion with `divide_by`"
                )
            if datum.status == "pending" and name not in self.accepted_pending_inputs:
                raise ValueError(
                    f"input {name!r} is pending verification; list it in `accepted_pending_inputs` "
                    "to let it enter the calculation"
                )
        stale = sorted(set(self.accepted_pending_inputs) - {n for n, d in self.inputs.items() if d.status == "pending"})
        if stale:
            raise ValueError(f"`accepted_pending_inputs` lists inputs that are not pending: {stale}")
        for name, datum in self.references.items():
            if datum.kind != "unverified_reference":
                raise ValueError(f"reference {name!r} must be an unverified_reference")
        if len(set(INFLATION_INPUTS) & set(self.inputs)) == 1:
            raise ValueError("provide both inflation inputs to convert the discount rate, or neither")
        if self.price_date > self.information_as_of:
            raise ValueError("`information_as_of` cannot be earlier than `price_date`")
        late = sorted(
            name
            for group in (self.inputs, self.context)
            for name, datum in group.items()
            if datum.as_of is not None and datum.as_of > self.information_as_of
        )
        if late:
            raise ValueError(f"figures dated after `information_as_of`: {late}")
        return self

    def value(self, name: str) -> float:
        """Value of an input in the case unit, after its declared conversion."""
        datum = self.inputs[name]
        if datum.divide_by is None:
            return datum.value
        return datum.value / self.inputs[datum.divide_by].value

    def source_ids(self) -> set[str]:
        groups = (self.inputs, self.context, self.references)
        return {d.source for group in groups for d in group.values() if d.source}


@dataclass
class CaseResult:
    """Model outputs for one case. Units follow the case (`currency`, `unit`)."""

    case_id: str
    revenue: list[float]
    ebitda: list[float]
    depreciation: list[float]
    nopat: list[float]
    wc_change: list[float]
    fcf: list[float]
    market_cap: float
    debt_to_total_capital_pct: float
    cost_of_debt_pretax_pct: float
    wacc: WACCResult
    discount_rate_pct: float
    dcf: DCFResult
    non_controlling_interests: float
    equity_value_to_shareholders: float
    value_per_share: float
    price_per_share: float
    terminal_value_share_of_ev: float
    shares_per_ads: float | None = None
    value_per_ads: float | None = None


@lru_cache(maxsize=1)
def load_sources() -> dict[str, Source]:
    raw = yaml.safe_load(_SOURCES_FILE.read_text(encoding="utf-8"))
    return {source_id: Source(**fields) for source_id, fields in raw.items()}


def list_cases() -> list[str]:
    return sorted(p.stem for p in _CASES_DIR.glob("*.yaml"))


def _publication_date(published: str | None) -> date | None:
    """Parse `YYYY-MM-DD` or `YYYY-MM` (first day of the month); anything else has no date."""
    if published is None:
        return None
    parts = published.split("-")
    try:
        if len(parts) == 3:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
    except ValueError:
        return None
    return None


def check_sources(case: Case) -> None:
    """Every cited source is registered and was published by `information_as_of`."""
    sources = load_sources()
    unknown = case.source_ids() - set(sources)
    if unknown:
        raise ValueError(f"case {case.case_id!r} cites unknown sources: {sorted(unknown)}")
    late = sorted(
        source_id
        for source_id in case.source_ids()
        if (published := _publication_date(sources[source_id].published)) is not None
        and published > case.information_as_of
    )
    if late:
        raise ValueError(
            f"case {case.case_id!r}: sources published after `information_as_of` "
            f"({case.information_as_of}): {late}"
        )


def load_case(case_id: str) -> Case:
    path = _CASES_DIR / f"{case_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"No case {case_id!r}. Available: {list_cases()}")
    case = Case(**yaml.safe_load(path.read_text(encoding="utf-8")))
    check_sources(case)
    return case


def project_fcf(case: Case) -> dict[str, list[float]]:
    """Five-year free cash flow projection from the case inputs.

    revenue_t = revenue_base * (1 + g)^t                     t = 1..5
    FCF_t     = EBIT_t * (1 - tax) + D&A_t - capex - wc% * (revenue_t - revenue_{t-1})
    """
    growth = case.value("revenue_growth_pct") / 100.0
    margin = case.value("ebitda_margin_pct") / 100.0
    da_pct = case.value("da_pct_of_revenue") / 100.0
    tax = case.value("tax_rate_pct") / 100.0
    wc_pct = case.value("wc_pct_of_revenue_change") / 100.0
    capex = case.value("capex_annual")
    base = case.value("revenue_base")

    revenue = [base * (1.0 + growth) ** t for t in range(1, HORIZON_YEARS + 1)]
    ebitda = [r * margin for r in revenue]
    depreciation = [r * da_pct for r in revenue]
    nopat = [(e - d) * (1.0 - tax) for e, d in zip(ebitda, depreciation, strict=True)]
    previous = [base, *revenue[:-1]]
    wc_change = [(r - p) * wc_pct for r, p in zip(revenue, previous, strict=True)]
    fcf = [
        n + d - capex - w
        for n, d, w in zip(nopat, depreciation, wc_change, strict=True)
    ]
    return {
        "revenue": revenue,
        "ebitda": ebitda,
        "depreciation": depreciation,
        "nopat": nopat,
        "wc_change": wc_change,
        "fcf": fcf,
    }


def evaluate_case(case: Case) -> CaseResult:
    """Run WACC, projection and DCF for a case.

    The case and its sources are validated again first, so a copy mutated after
    loading cannot carry an input that the rules would have rejected.
    """
    case = Case.model_validate(case.model_dump())
    check_sources(case)
    debt = case.value("total_debt")
    market_cap = case.value("shares_outstanding_m") * case.value("price_per_share")
    d_over_v_pct = debt / (debt + market_cap) * 100.0
    risk_free = case.value("risk_free_rate_pct")
    cost_of_debt = risk_free + case.value("sovereign_default_spread_pct")

    premiums: dict[str, float] = {name: case.value(name) for name in PATH_INPUTS[case.wacc_path]}
    wacc = compute_wacc(
        WACCInputs(
            country=case.country,
            risk_free_rate_pct=risk_free,
            beta_unlevered=case.value("beta_unlevered"),
            debt_to_total_capital_pct=d_over_v_pct,
            cost_of_debt_pretax_pct=cost_of_debt,
            tax_rate_pct=case.value("tax_rate_pct"),
            **premiums,
        )
    )

    discount_rate = wacc.wacc_pct
    if "inflation_rate_currency_pct" in case.inputs:
        discount_rate = convert_rate_between_currencies(
            wacc.wacc_pct,
            inflation_from_pct=case.value("inflation_rate_currency_pct"),
            inflation_to_pct=case.value("inflation_case_currency_pct"),
        )

    projection = project_fcf(case)
    dcf = dcf_valuation(
        fcf_explicit=projection["fcf"],
        wacc_pct=discount_rate,
        terminal_growth_pct=case.value("terminal_growth_pct"),
        net_debt=debt - case.value("cash"),
        method="auto",
    )
    minorities = case.value("non_controlling_interests") if "non_controlling_interests" in case.inputs else 0.0
    equity_to_shareholders = dcf.equity_value - minorities
    value_per_share = equity_to_shareholders / case.value("shares_outstanding_m")
    # A company listed through depositary shares is compared in that unit: shares per ADS x value per share.
    ratio = case.context["shares_per_ads"].value if "shares_per_ads" in case.context else None
    return CaseResult(
        case_id=case.case_id,
        market_cap=market_cap,
        debt_to_total_capital_pct=d_over_v_pct,
        cost_of_debt_pretax_pct=cost_of_debt,
        wacc=wacc,
        discount_rate_pct=discount_rate,
        dcf=dcf,
        non_controlling_interests=minorities,
        equity_value_to_shareholders=equity_to_shareholders,
        value_per_share=value_per_share,
        price_per_share=case.value("price_per_share"),
        terminal_value_share_of_ev=dcf.terminal_value_pv / dcf.enterprise_value,
        shares_per_ads=ratio,
        value_per_ads=None if ratio is None else value_per_share * ratio,
        **projection,
    )


__all__ = [
    "Source",
    "Datum",
    "Case",
    "CaseResult",
    "load_sources",
    "list_cases",
    "load_case",
    "check_sources",
    "project_fcf",
    "evaluate_case",
]
