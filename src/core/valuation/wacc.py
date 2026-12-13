"""
WACC with an explicit country risk premium.

Standard WACC:
    WACC = ke * E/(D+E) + kd * (1 - t) * D/(D+E)

Cost of equity (two alternative paths, never both):
    Path A:  ke = rf + beta_levered * total_ERP
             (total ERP = mature-market ERP + country risk premium)
    Path B:  ke = rf + beta_levered * mature_ERP + CRP + fx_risk + size

Currency: every rate must be in the same currency. The defaults below are U.S.
dollar rates (U.S. Treasury risk-free rate, Damodaran premiums over it, and a
dollar cost of debt). To discount cash flows in another currency, convert the
resulting rate with `convert_rate_between_currencies`.

Data: Aswath Damodaran, "Country Default Spreads and Risk Premiums"
(https://pages.stern.nyu.edu/~adamodar/pc/datasets/ctryprem.xlsx). The edition
and cell references of each default are recorded next to the values and in
`data/sources/sources.yaml`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Country(str, Enum):
    COLOMBIA = "CO"
    ARGENTINA = "AR"
    MEXICO = "MX"
    CHILE = "CL"
    BRAZIL = "BR"
    PERU = "PE"
    UNITED_STATES = "US"  # baseline; no country risk premium


class WACCInputs(BaseModel):
    """Inputs to compute WACC.

    Two ways to specify country risk:

    Mode 1 (recommended for non-AR, non-Venezuela Latam):
        Set `equity_risk_premium_pct` to Damodaran TOTAL ERP (already includes CRP).
        Set `country_risk_premium_pct = 0`.

    Mode 2 (decomposable):
        Set `mature_erp_pct` to the mature market premium of the edition you cite.
        Set `country_risk_premium_pct` to the country risk premium (or a sovereign spread).
        Leave `fx_risk_premium_pct = 0` when cash flows and rates share a currency;
        adding it on top of a same-currency rate double-counts currency risk.
        Leave `equity_risk_premium_pct = None` to use the decomposable components.

    Unknown fields are rejected (`extra="forbid"`), so a misspelled or unsupported
    input raises instead of being silently ignored.

    Damodaran's "total ERP" already includes CRP for the country.
    Adding CRP again would double-count. This model lets you choose either path.
    """

    model_config = ConfigDict(extra="forbid")

    country: Country
    risk_free_rate_pct: float = Field(..., ge=0, le=30, description="Risk-free rate, same currency as every other rate")

    # Path A: Damodaran total ERP (mature + CRP combined). Use this OR the decomposable components below.
    equity_risk_premium_pct: float | None = Field(
        None, ge=0, le=30,
        description="Damodaran TOTAL ERP for the country (mature + CRP). Use ONLY this if you don't decompose."
    )

    # Path B: Decomposable components (for AR, VE, or any country with FX risk)
    mature_erp_pct: float | None = Field(None, ge=0, le=20, description="Mature market ERP (Damodaran, July 2026 edition: 4.20%)")
    country_risk_premium_pct: float = Field(0.0, ge=0, le=30, description="Country risk premium (Path B only)")
    fx_risk_premium_pct: float = Field(0.0, ge=0, le=30, description="Expected depreciation vs inflation differential (AR only)")

    beta_unlevered: float = Field(..., ge=0.1, le=3.0, description="Industry beta from Damodaran")
    debt_to_total_capital_pct: float = Field(..., ge=0, le=100, description="Target D/(D+E)")
    cost_of_debt_pretax_pct: float = Field(..., ge=0, le=50, description="Pre-tax cost of debt, same currency as the risk-free rate")
    tax_rate_pct: float = Field(..., ge=0, le=50, description="Effective corporate tax rate")

    size_premium_pct: float = Field(0.0, ge=0, le=10, description="Size premium for small caps (Duff & Phelps)")

    @model_validator(mode="after")
    def _validate_erp_path(self) -> WACCInputs:
        """Either equity_risk_premium_pct OR mature_erp_pct must be set, not both."""
        if self.equity_risk_premium_pct is None and self.mature_erp_pct is None:
            raise ValueError(
                "Must provide either `equity_risk_premium_pct` (Damodaran total ERP) "
                "OR `mature_erp_pct` (decomposable). See docstring."
            )
        if self.equity_risk_premium_pct is not None and self.mature_erp_pct is not None:
            raise ValueError(
                "Provide either `equity_risk_premium_pct` OR `mature_erp_pct`, not both. "
                "Using both double-counts CRP."
            )
        if self.equity_risk_premium_pct is not None and self.country_risk_premium_pct != 0.0:
            raise ValueError(
                "`country_risk_premium_pct` must be 0 with `equity_risk_premium_pct`: the total "
                "ERP already contains the country premium. Use `mature_erp_pct` to add it separately."
            )
        return self

    @field_validator("risk_free_rate_pct", "country_risk_premium_pct", "fx_risk_premium_pct",
                     "beta_unlevered", "debt_to_total_capital_pct", "cost_of_debt_pretax_pct", "tax_rate_pct")
    @classmethod
    def _finite(cls, v: float) -> float:
        if v != v:  # NaN check
            raise ValueError("NaN not allowed")
        return float(v)


@dataclass
class WACCResult:
    cost_of_equity_pct: float
    cost_of_debt_after_tax_pct: float
    wacc_pct: float
    # Premiums added separately from beta x ERP (explicit CRP plus FX premium).
    # It is 0 on Path A, where the country premium is embedded in the total ERP.
    country_risk_premium_applied_pct: float
    components: dict


def relever_beta(
    beta_unlevered: float,
    debt_to_equity: float,
    tax_rate_pct: float,
) -> float:
    """Re-lever a beta using the Hamada formula.

    beta_levered = beta_unlevered * (1 + (1 - t) * D/E)
    """
    tax_rate = tax_rate_pct / 100.0
    return beta_unlevered * (1.0 + (1.0 - tax_rate) * debt_to_equity)


def compute_wacc(inputs: WACCInputs) -> WACCResult:
    """Compute WACC with country risk premium adjustment.

    Cost of equity formula (CAPM with country + FX risk):
        Ke = Rf + β_levered × ERP_effective + CRP + FX_risk + size_premium

    Where ERP_effective is one of:
        Path A: `equity_risk_premium_pct` (Damodaran total, includes CRP)
        Path B: `mature_erp_pct` (just the mature market portion; CRP added separately)

    Cost of debt and WACC follow the standard formula.

    The inputs are validated again, so an instance altered after construction
    cannot carry a combination the model rejects.
    """
    inputs = WACCInputs.model_validate(inputs.model_dump())
    d_over_v = inputs.debt_to_total_capital_pct / 100.0
    e_over_v = 1.0 - d_over_v

    if d_over_v > 0 and e_over_v > 0:
        debt_to_equity = d_over_v / e_over_v
    else:
        debt_to_equity = 0.0

    beta_levered = relever_beta(
        beta_unlevered=inputs.beta_unlevered,
        debt_to_equity=debt_to_equity,
        tax_rate_pct=inputs.tax_rate_pct,
    )

    # Decide which ERP path to use
    if inputs.equity_risk_premium_pct is not None:
        # Path A: Damodaran total ERP (already includes CRP). Do NOT add CRP again.
        erp_effective = inputs.equity_risk_premium_pct
        crp_applied = 0.0  # already inside ERP
    else:
        # Path B: mature ERP + CRP + FX risk (decomposable for AR, VE)
        erp_effective = inputs.mature_erp_pct or 0.0
        crp_applied = inputs.country_risk_premium_pct

    cost_of_equity = (
        inputs.risk_free_rate_pct
        + beta_levered * erp_effective
        + crp_applied
        + inputs.fx_risk_premium_pct
        + inputs.size_premium_pct
    )

    cost_of_debt_after_tax = inputs.cost_of_debt_pretax_pct * (1.0 - inputs.tax_rate_pct / 100.0)

    wacc = cost_of_equity * e_over_v + cost_of_debt_after_tax * d_over_v

    return WACCResult(
        cost_of_equity_pct=cost_of_equity,
        cost_of_debt_after_tax_pct=cost_of_debt_after_tax,
        wacc_pct=wacc,
        country_risk_premium_applied_pct=crp_applied + inputs.fx_risk_premium_pct,
        components={
            "rf": inputs.risk_free_rate_pct,
            "beta_levered": beta_levered,
            "erp_effective": erp_effective,
            "crp": crp_applied,
            "fx_risk": inputs.fx_risk_premium_pct,
            "size_premium": inputs.size_premium_pct,
            "kd_pretax": inputs.cost_of_debt_pretax_pct,
            "kd_after_tax": cost_of_debt_after_tax,
            "D_over_V": d_over_v,
            "E_over_V": e_over_v,
            "erp_path": "A_total_Damodaran" if inputs.equity_risk_premium_pct is not None else "B_decomposable",
        },
    )


# ------------------------------------------------------------
# Defaults, all in U.S. dollars and all dated.
#
# Premiums: Damodaran, "Country Default Spreads and Risk Premiums", edition dated
#   2026-07-01 ("Default spreads corrected on July 9, 2026"; file ctrypremJuly26.xlsx,
#   Last-Modified 2026-07-10), sheet "ERPs by country": column D rating-based default
#   spread, column E total equity risk premium, column F country risk premium.
#   File SHA-256 8d7237c4...48c60a, read 2026-12-13. In that edition total ERP - CRP
#   equals the mature market premium (4.20%, cell E3) for every country;
#   `tests/unit/test_wacc.py` enforces it. The January 2026 edition (mature premium
#   4.23%, Mexico rated Baa2) is registered as damodaran_ctryprem_jan2026.
# Risk-free rate: 4.45%, the U.S. 10-year Treasury rate Damodaran enters in his July
#   2026 implied-premium calculator (ERPJuly26.xlsx, 'Impl premium calculator'!B10),
#   so the rate and the premiums share one valuation date. The Treasury par yield was
#   4.44% on 2026-06-30 and 4.48% on 2026-07-01 (Daily Treasury Par Yield Curve Rates,
#   https://home.treasury.gov). It is not today's yield: pass your own `rf` when the
#   valuation date differs.
# Cost of debt: risk-free rate + the country's rating-based default spread. It is
#   a dollar rate for a borrower with the sovereign's credit risk; a company with
#   its own credit spread should pass its own figure.
# Tax rates: Damodaran's "Country Tax Rates" sheet of the same file, except the
#   United States, which uses the 21% federal statutory rate (Damodaran lists 25%
#   including state taxes).
# ------------------------------------------------------------

RISK_FREE_RATE_PCT = 4.45
MATURE_MARKET_ERP_PCT = 4.20


@dataclass
class CountryDefaults:
    """Dated, U.S.-dollar default inputs for one country."""

    country: Country
    risk_free_rate_pct: float
    equity_risk_premium_pct: float  # Damodaran total ERP (mature + CRP), column E
    country_risk_premium_pct: float  # Damodaran CRP, column F
    default_spread_pct: float  # Damodaran rating-based default spread, column D
    tax_rate_pct: float

    @property
    def cost_of_debt_pretax_pct(self) -> float:
        return self.risk_free_rate_pct + self.default_spread_pct


def _defaults(country: Country, erp: float, crp: float, spread: float, tax: float) -> CountryDefaults:
    return CountryDefaults(
        country=country,
        risk_free_rate_pct=RISK_FREE_RATE_PCT,
        equity_risk_premium_pct=erp,
        country_risk_premium_pct=crp,
        default_spread_pct=spread,
        tax_rate_pct=tax,
    )


# Row numbers refer to sheet "ERPs by country" of the July 2026 edition.
DEFAULTS_2026 = {
    Country.COLOMBIA: _defaults(Country.COLOMBIA, erp=6.92, crp=2.72, spread=1.75, tax=35.0),  # row 41, Baa3
    Country.ARGENTINA: _defaults(Country.ARGENTINA, erp=13.48, crp=9.28, spread=5.97, tax=35.0),  # row 13, Caa1
    Country.UNITED_STATES: _defaults(Country.UNITED_STATES, erp=4.42, crp=0.22, spread=0.22, tax=21.0),  # row 160, Aa1
    Country.MEXICO: _defaults(Country.MEXICO, erp=6.92, crp=2.72, spread=1.75, tax=30.0),  # row 102, Baa3
    Country.CHILE: _defaults(Country.CHILE, erp=5.25, crp=1.05, spread=0.67, tax=27.0),  # row 39, A2
    Country.BRAZIL: _defaults(Country.BRAZIL, erp=7.30, crp=3.10, spread=1.99, tax=34.0),  # row 31, Ba1
    Country.PERU: _defaults(Country.PERU, erp=6.18, crp=1.98, spread=1.27, tax=29.5),  # row 122, Baa1
}


def convert_rate_between_currencies(
    rate_pct: float,
    inflation_from_pct: float,
    inflation_to_pct: float,
) -> float:
    """Restate a discount rate in another currency using the expected inflation differential.

    rate_to = (1 + rate_from) * (1 + inflation_to) / (1 + inflation_from) - 1

    Use it when cash flows are in a currency other than that of the rate. Both
    inflation figures must be expectations over the same horizon.
    """
    if inflation_from_pct <= -100.0 or inflation_to_pct <= -100.0:
        raise ValueError("Inflation must be greater than -100%")
    converted = (1.0 + rate_pct / 100.0) * (1.0 + inflation_to_pct / 100.0) / (1.0 + inflation_from_pct / 100.0) - 1.0
    return converted * 100.0


def wacc_from_defaults(
    country: Country,
    beta_unlevered: float = 1.0,
    debt_to_total_capital_pct: float = 30.0,
) -> WACCResult:
    """Compute WACC using calibrated defaults + user-provided beta and capital structure.

    This is the convenience function most API calls will use.
    Uses Path A: Damodaran total ERP (which already includes CRP).
    """
    defaults = DEFAULTS_2026[country]
    inputs = WACCInputs(
        country=country,
        risk_free_rate_pct=defaults.risk_free_rate_pct,
        equity_risk_premium_pct=defaults.equity_risk_premium_pct,
        country_risk_premium_pct=0.0,  # Path A: CRP already inside equity_risk_premium_pct
        beta_unlevered=beta_unlevered,
        debt_to_total_capital_pct=debt_to_total_capital_pct,
        cost_of_debt_pretax_pct=defaults.cost_of_debt_pretax_pct,
        tax_rate_pct=defaults.tax_rate_pct,
    )
    return compute_wacc(inputs)


def wacc_decomposable(
    country: Country,
    mature_erp_pct: float,
    country_risk_premium_pct: float,
    fx_risk_premium_pct: float = 0.0,
    beta_unlevered: float = 1.0,
    debt_to_total_capital_pct: float = 30.0,
    risk_free_rate_pct: float | None = None,
    cost_of_debt_pretax_pct: float | None = None,
    tax_rate_pct: float | None = None,
) -> WACCResult:
    """Compute WACC using decomposable components (Path B).

    The cost of equity is built from a mature-market ERP plus an explicit country
    risk premium (and, only if justified, an FX premium). The country defaults
    are used for any unspecified parameter.
    """
    defaults = DEFAULTS_2026[country]
    inputs = WACCInputs(
        country=country,
        risk_free_rate_pct=risk_free_rate_pct if risk_free_rate_pct is not None else defaults.risk_free_rate_pct,
        mature_erp_pct=mature_erp_pct,
        country_risk_premium_pct=country_risk_premium_pct,
        fx_risk_premium_pct=fx_risk_premium_pct,
        beta_unlevered=beta_unlevered,
        debt_to_total_capital_pct=debt_to_total_capital_pct,
        cost_of_debt_pretax_pct=cost_of_debt_pretax_pct if cost_of_debt_pretax_pct is not None else defaults.cost_of_debt_pretax_pct,
        tax_rate_pct=tax_rate_pct if tax_rate_pct is not None else defaults.tax_rate_pct,
    )
    return compute_wacc(inputs)


__all__ = [
    "Country",
    "WACCInputs",
    "WACCResult",
    "CountryDefaults",
    "DEFAULTS_2026",
    "relever_beta",
    "compute_wacc",
    "wacc_from_defaults",
    "wacc_decomposable",
    "convert_rate_between_currencies",
    "RISK_FREE_RATE_PCT",
    "MATURE_MARKET_ERP_PCT",
]
