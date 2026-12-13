
"""Test that all Latam countries produce monotonically reasonable WACC rankings."""

from src.core.valuation import Country, wacc_from_defaults
from src.core.valuation.wacc import DEFAULTS_2026


def test_all_countries_have_defaults_and_a_wacc_between_its_components():
    """Every country has defaults, and its WACC lies between the after-tax cost of debt and the cost of equity."""
    for c in Country:
        r = wacc_from_defaults(c, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        assert r.cost_of_debt_after_tax_pct < r.wacc_pct < r.cost_of_equity_pct, c.value


def test_country_risk_ordering():
    """Lower credit rating => higher WACC."""
    us = wacc_from_defaults(Country.UNITED_STATES, 1.0, 30.0)
    cl = wacc_from_defaults(Country.CHILE, 1.0, 30.0)        # A2
    mx = wacc_from_defaults(Country.MEXICO, 1.0, 30.0)       # Baa3 since the July 2026 edition
    co = wacc_from_defaults(Country.COLOMBIA, 1.0, 30.0)     # Baa3
    br = wacc_from_defaults(Country.BRAZIL, 1.0, 30.0)       # Ba1
    ar = wacc_from_defaults(Country.ARGENTINA, 1.0, 30.0)    # Caa1
    # Ordering should follow sovereign ratings
    assert us.wacc_pct < cl.wacc_pct, f"US {us.wacc_pct:.2f}% should be < CL {cl.wacc_pct:.2f}%"
    assert cl.wacc_pct < mx.wacc_pct, f"CL {cl.wacc_pct:.2f}% should be < MX {mx.wacc_pct:.2f}%"
    # Mexico and Colombia share a rating (Baa3), hence the same premiums and spread; their WACC
    # differs only through the tax shield (30% against 35%), so no order between them is asserted.
    assert DEFAULTS_2026[Country.MEXICO].equity_risk_premium_pct == DEFAULTS_2026[Country.COLOMBIA].equity_risk_premium_pct
    assert DEFAULTS_2026[Country.MEXICO].default_spread_pct == DEFAULTS_2026[Country.COLOMBIA].default_spread_pct
    assert cl.wacc_pct < co.wacc_pct, f"CL {cl.wacc_pct:.2f}% should be < CO {co.wacc_pct:.2f}%"
    assert mx.wacc_pct < br.wacc_pct, f"MX {mx.wacc_pct:.2f}% should be < BR {br.wacc_pct:.2f}%"
    assert co.wacc_pct < br.wacc_pct, f"CO {co.wacc_pct:.2f}% should be < BR {br.wacc_pct:.2f}%"
    assert br.wacc_pct < ar.wacc_pct, f"BR {br.wacc_pct:.2f}% should be < AR {ar.wacc_pct:.2f}%"


def test_argentina_has_the_highest_default_wacc():
    """Argentina has the lowest sovereign rating of the set, hence the highest default WACC.

    An earlier version asserted "at least 2x Chile". That multiple came from
    unsourced defaults; with the sourced July 2026 figures the ratio is about 1.9.
    """
    ar = wacc_from_defaults(Country.ARGENTINA, 1.0, 30.0)
    others = [c for c in Country if c is not Country.ARGENTINA]
    assert all(ar.wacc_pct > wacc_from_defaults(c, 1.0, 30.0).wacc_pct for c in others)
