"""Country parameters the questionnaire needs, each with its provenance.

One YAML file per country in `data/countries/`. Every value is a `Datum`: a
fact with source, locator and date, or an assumption with a note saying who
chose it and why. Sources are registered in `data/sources/sources.yaml`.

These are defaults. A questionnaire can override any of them, and the result
lists what was used. Adding a country means adding one file; no code changes.

Calendar: a plan whose first year is not stated starts the year after the
country file was reviewed (`default_first_year`). Year-dependent values (the
expected inflation path and a legislated tax schedule) follow that calendar.
"""

from __future__ import annotations

from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from ..financiero import LossCarryforward
from ..valuation.cases import Datum, load_sources

ASSET_CLASSES = ("buildings", "machinery", "furniture", "vehicles", "computers")
_COUNTRIES_DIR = Path(__file__).resolve().parents[3] / "data" / "countries"


class TaxLossRule(BaseModel):
    """How long, and how much of a year's profit, earlier tax losses may offset; with provenance."""

    model_config = ConfigDict(extra="forbid")

    years: int | None = None
    cap_share: float = 1.0
    indexed: bool = False
    kind: Literal["fact", "assumption"]
    source: str | None = None
    locator: str | None = None
    as_of: date | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _check(self) -> TaxLossRule:
        if self.kind == "fact" and not (self.source and self.locator and self.as_of):
            raise ValueError("a fact needs `source`, `locator` and `as_of`")
        if self.kind == "assumption" and not self.note:
            raise ValueError("an assumption needs a `note` stating who chose it and why")
        self.rule()  # validates years and cap_share
        return self

    def rule(self) -> LossCarryforward:
        return LossCarryforward(years=self.years, cap_share=self.cap_share, indexed=self.indexed)

    def describe(self) -> str:
        span = "no time limit" if self.years is None else f"{self.years} years"
        cap = "" if self.cap_share == 1.0 else f", up to {self.cap_share:.0%} of each year's profit"
        return f"{span}{cap}{', indexed' if self.indexed else ''}"


class CountryPack(BaseModel):
    """Defaults for one country. Rates are ratios (0.35 = 35%); money is in the local currency."""

    model_config = ConfigDict(extra="forbid")

    country: str
    name: str
    currency: str
    reviewed: date
    minimum_wage_monthly: Datum
    corporate_tax_rate: Datum
    corporate_tax_schedule: dict[int, Datum] = {}
    expected_inflation: Datum
    expected_inflation_path: dict[int, Datum] = {}
    latest_inflation: Datum | None = None
    employer_cost_factor: Datum
    depreciation_years: dict[str, Datum]
    small_business_lending_rate: Datum | None = None
    tax_loss_carryforward: TaxLossRule | None = None
    survival: dict[int, Datum] = {}
    sales_per_business: dict[str, Datum] = {}
    notes: list[str] = []

    @model_validator(mode="after")
    def _check(self) -> CountryPack:
        missing = set(ASSET_CLASSES) - set(self.depreciation_years)
        if missing:
            raise ValueError(f"depreciation_years lacks {sorted(missing)}")
        if not 0 <= self.corporate_tax_rate.value < 1:
            raise ValueError("corporate_tax_rate must be a ratio between 0 and 1")
        if any(not 0 <= d.value < 1 for d in self.corporate_tax_schedule.values()):
            raise ValueError("corporate_tax_schedule must hold ratios between 0 and 1")
        if not -0.5 < self.expected_inflation.value < 5:
            raise ValueError("expected_inflation must be a ratio (0.03 = 3%)")
        if any(not -0.5 < d.value < 5 for d in self.expected_inflation_path.values()):
            raise ValueError("expected_inflation_path must hold ratios (0.03 = 3%)")
        if self.employer_cost_factor.value < 1:
            raise ValueError("employer_cost_factor is total employer cost over 12 gross monthly salaries; it cannot be below 1")
        if self.minimum_wage_monthly.value <= 0:
            raise ValueError("minimum_wage_monthly must be positive")
        if any(d.value <= 0 for d in self.depreciation_years.values()):
            raise ValueError("depreciation lives must be positive")
        years = sorted(self.survival)
        shares = [self.survival[y].value for y in years]
        if any(not 0 <= s <= 1 for s in shares) or shares != sorted(shares, reverse=True):
            raise ValueError("survival must be shares between 0 and 1 that do not rise with age")
        if any(y < 1 for y in years):
            raise ValueError("survival years start at 1")
        return self

    def data(self) -> dict[str, Datum]:
        """Every datum of the pack by a flat name."""
        flat: dict[str, Datum] = {
            "minimum_wage_monthly": self.minimum_wage_monthly,
            "corporate_tax_rate": self.corporate_tax_rate,
            "expected_inflation": self.expected_inflation,
            "employer_cost_factor": self.employer_cost_factor,
        }
        flat.update({f"corporate_tax_schedule.{k}": v for k, v in self.corporate_tax_schedule.items()})
        flat.update({f"expected_inflation_path.{k}": v for k, v in self.expected_inflation_path.items()})
        flat.update({f"depreciation_years.{k}": v for k, v in self.depreciation_years.items()})
        if self.latest_inflation is not None:
            flat["latest_inflation"] = self.latest_inflation
        if self.small_business_lending_rate is not None:
            flat["small_business_lending_rate"] = self.small_business_lending_rate
        flat.update({f"survival.{k}": v for k, v in self.survival.items()})
        flat.update({f"sales_per_business.{k}": v for k, v in self.sales_per_business.items()})
        return flat

    def source_ids(self) -> set[str]:
        ids = {d.source for d in self.data().values() if d.source}
        if self.tax_loss_carryforward is not None and self.tax_loss_carryforward.source:
            ids.add(self.tax_loss_carryforward.source)
        return ids

    @property
    def default_first_year(self) -> int:
        """Calendar year of year 1 when a questionnaire does not state it: the year after the review."""
        return self.reviewed.year + 1

    def tax_rate_datum(self, year: int) -> tuple[str, Datum]:
        """The corporate tax rate that applies to a calendar year, and the name of its entry.

        The latest entry of the schedule not after that year; the general rate
        when there is no schedule or the year comes before it.
        """
        known = [y for y in self.corporate_tax_schedule if y <= year]
        if not known:
            return "corporate_tax_rate", self.corporate_tax_rate
        chosen = max(known)
        return f"corporate_tax_schedule.{chosen}", self.corporate_tax_schedule[chosen]

    def tax_rates(self, first_year: int, years: int) -> list[float]:
        """Corporate tax rate of each projected year, starting with calendar year `first_year`."""
        return [self.tax_rate_datum(year)[1].value for year in range(first_year, first_year + years)]

    def inflation_datum(self, year: int) -> tuple[str, Datum]:
        """The expected inflation of a calendar year, and the name of its entry.

        The path where it covers the year; the first entry of the path for
        earlier years; the long-run `expected_inflation` after the path ends,
        and for every year when there is no path.
        """
        path = self.expected_inflation_path
        if not path or year > max(path):
            return "expected_inflation", self.expected_inflation
        chosen = year if year in path else min(path) if year < min(path) else max(y for y in path if y <= year)
        return f"expected_inflation_path.{chosen}", path[chosen]

    def inflation_rates(self, first_year: int, years: int) -> list[float]:
        """Expected inflation of each projected year, starting with calendar year `first_year`."""
        return [self.inflation_datum(year)[1].value for year in range(first_year, first_year + years)]

    def survival_curve(self, years: int) -> list[float] | None:
        """Share of new firms alive at the end of years 1..`years`, or None when the pack has no data.

        Missing years are interpolated at a constant yearly rate between the
        published ages; beyond the last published age the last yearly rate is kept.
        """
        if not self.survival:
            return None
        known = {0: 1.0, **{age: datum.value for age, datum in self.survival.items()}}
        ages = sorted(known)
        curve = []
        for year in range(1, years + 1):
            if year in known:
                curve.append(known[year])
                continue
            before = max(a for a in ages if a < year)
            later = [a for a in ages if a > year]
            if later:
                after = later[0]
                rate = (known[after] / known[before]) ** (1.0 / (after - before)) if known[before] > 0 else 0.0
            else:
                previous = ages[-2]
                rate = (known[before] / known[previous]) ** (1.0 / (before - previous)) if known[previous] > 0 else 0.0
            curve.append(known[before] * rate ** (year - before))
        return curve


def list_country_packs() -> list[str]:
    return sorted(p.stem.upper() for p in _COUNTRIES_DIR.glob("*.yaml"))


@cache
def load_country_pack(country: str) -> CountryPack:
    path = _COUNTRIES_DIR / f"{country.lower()}.yaml"
    if not path.is_file():
        raise ValueError(f"no country pack for {country!r}; available: {list_country_packs()}")
    pack = CountryPack(**yaml.safe_load(path.read_text(encoding="utf-8")))
    if pack.country != country.upper():
        raise ValueError(f"{path.name} declares country {pack.country!r}")
    unknown = pack.source_ids() - set(load_sources())
    if unknown:
        raise ValueError(f"country pack {pack.country} cites unknown sources: {sorted(unknown)}")
    return pack
