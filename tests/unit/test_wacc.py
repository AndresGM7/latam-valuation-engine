"""Unit tests for WACC with country risk premium."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.core.valuation.wacc import (
    DEFAULTS_2026,
    MATURE_MARKET_ERP_PCT,
    RISK_FREE_RATE_PCT,
    Country,
    WACCInputs,
    compute_wacc,
    convert_rate_between_currencies,
    relever_beta,
    wacc_decomposable,
    wacc_from_defaults,
)


class TestWACCRelativity:
    """The killer feature: WACC differs by country risk."""

    def test_argentina_wacc_higher_than_usa(self):
        ar = wacc_from_defaults(Country.ARGENTINA, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        us = wacc_from_defaults(Country.UNITED_STATES, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        assert ar.wacc_pct > us.wacc_pct, f"AR WACC ({ar.wacc_pct}) should exceed US WACC ({us.wacc_pct})"

    def test_argentina_wacc_higher_than_colombia(self):
        ar = wacc_from_defaults(Country.ARGENTINA, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        co = wacc_from_defaults(Country.COLOMBIA, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        assert ar.wacc_pct > co.wacc_pct

    def test_colombia_wacc_higher_than_usa(self):
        co = wacc_from_defaults(Country.COLOMBIA, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        us = wacc_from_defaults(Country.UNITED_STATES, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        assert co.wacc_pct > us.wacc_pct

    def test_country_risk_premium_applied_only_for_latam(self):
        # Path A (Damodaran total ERP): CRP_applied=0 by definition, but WACC > US proves it
        ar = wacc_from_defaults(Country.ARGENTINA)
        us = wacc_from_defaults(Country.UNITED_STATES)
        # In Path A, crp_applied=0, but the total ERP carries the risk
        assert ar.wacc_pct > us.wacc_pct
        # Path B makes the decomposition explicit
        ar_b = wacc_decomposable(
            country=Country.ARGENTINA,
            mature_erp_pct=5.5,
            country_risk_premium_pct=9.71,
            fx_risk_premium_pct=0.0,
            beta_unlevered=1.0,
            debt_to_total_capital_pct=30.0,
        )
        assert ar_b.country_risk_premium_applied_pct > 0
        us_b = wacc_decomposable(
            country=Country.UNITED_STATES,
            mature_erp_pct=5.5,
            country_risk_premium_pct=0.0,
            beta_unlevered=1.0,
            debt_to_total_capital_pct=30.0,
        )
        assert us_b.country_risk_premium_applied_pct == 0


class TestReleverBeta:
    def test_zero_debt_returns_unlevered(self):
        assert relever_beta(beta_unlevered=1.2, debt_to_equity=0.0, tax_rate_pct=30.0) == pytest.approx(1.2)

    def test_higher_leverage_increases_beta(self):
        b_low = relever_beta(1.0, debt_to_equity=0.0, tax_rate_pct=30.0)
        b_high = relever_beta(1.0, debt_to_equity=1.0, tax_rate_pct=30.0)
        assert b_high > b_low

    def test_higher_tax_lowers_levered_beta(self):
        b_low_tax = relever_beta(1.0, debt_to_equity=1.0, tax_rate_pct=0.0)
        b_high_tax = relever_beta(1.0, debt_to_equity=1.0, tax_rate_pct=40.0)
        assert b_high_tax < b_low_tax


class TestWACCComponents:
    def test_wacc_is_between_ke_and_kd(self):
        r = wacc_from_defaults(Country.COLOMBIA, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        lo = min(r.cost_of_equity_pct, r.cost_of_debt_after_tax_pct)
        hi = max(r.cost_of_equity_pct, r.cost_of_debt_after_tax_pct)
        assert lo <= r.wacc_pct <= hi

    def test_components_dict_has_required_keys(self):
        r = wacc_from_defaults(Country.COLOMBIA)
        for key in ["rf", "beta_levered", "erp_effective", "crp", "fx_risk",
                    "kd_pretax", "kd_after_tax", "D_over_V", "E_over_V", "erp_path"]:
            assert key in r.components


class TestCountryPremiumEffect:
    def test_explicit_premium_moves_cost_of_equity_one_for_one(self):
        """Same inputs except the country premium: the cost of equity differs by exactly that premium."""
        common = dict(
            country=Country.COLOMBIA, mature_erp_pct=4.23, beta_unlevered=1.0,
            debt_to_total_capital_pct=30.0, risk_free_rate_pct=4.18,
            cost_of_debt_pretax_pct=6.0, tax_rate_pct=35.0,
        )
        without = wacc_decomposable(country_risk_premium_pct=0.0, **common)
        with_crp = wacc_decomposable(country_risk_premium_pct=5.0, **common)
        assert with_crp.cost_of_equity_pct - without.cost_of_equity_pct == pytest.approx(5.0)
        assert with_crp.wacc_pct - without.wacc_pct == pytest.approx(5.0 * 0.7)

    @pytest.mark.parametrize("beta", [0.8, 1.5])
    def test_total_erp_path_scales_the_premium_by_beta(self, beta):
        """Path A with no debt: Ke = rf + beta x total ERP, so the embedded country premium scales with beta.

        Colombia, January 2026: rf 4.18, total ERP 7.08. With beta 1.5 the cost of
        equity is 4.18 + 1.5 x 7.08 = 14.80; adding the premium outside beta
        would give 4.18 + 1.5 x 4.23 + 2.85 = 13.375.
        """
        r = wacc_from_defaults(Country.COLOMBIA, beta_unlevered=beta, debt_to_total_capital_pct=0.0)
        assert r.cost_of_equity_pct == pytest.approx(4.18 + beta * 7.08)

    def test_inputs_altered_after_construction_are_validated_again(self):
        inputs = WACCInputs(
            country=Country.COLOMBIA, risk_free_rate_pct=4.0, beta_unlevered=1.0,
            debt_to_total_capital_pct=30.0, cost_of_debt_pretax_pct=6.0, tax_rate_pct=35.0,
            equity_risk_premium_pct=7.0,
        )
        altered = inputs.model_copy(update={"country_risk_premium_pct": 5.0})
        with pytest.raises(ValidationError, match="must be 0 with"):
            compute_wacc(altered)

    def test_separate_premium_on_top_of_total_erp_is_rejected(self):
        """Path A already contains the country premium; a second one would be ignored or double-counted."""
        with pytest.raises(ValidationError, match="must be 0 with"):
            WACCInputs(
                country=Country.COLOMBIA, risk_free_rate_pct=4.0, beta_unlevered=1.0,
                debt_to_total_capital_pct=30.0, cost_of_debt_pretax_pct=6.0, tax_rate_pct=35.0,
                equity_risk_premium_pct=7.0, country_risk_premium_pct=5.0,
            )


class TestDefaultsMatchTheirSource:
    """DEFAULTS_2026 quotes Damodaran's January 2026 edition (see wacc.py for cells).

    The source workbook is not redistributed, so these tests cannot read it.
    They are a double-entry check: the values below were transcribed from the
    workbook separately from the constants in wacc.py.
    """

    @pytest.mark.parametrize("country", list(Country))
    def test_total_erp_minus_crp_is_the_mature_market_premium(self, country):
        """In the source, total ERP = mature premium + CRP for every country.

        Tolerance 0.011: both published figures are rounded to two decimals.
        """
        d = DEFAULTS_2026[country]
        implied = d.equity_risk_premium_pct - d.country_risk_premium_pct
        assert implied == pytest.approx(MATURE_MARKET_ERP_PCT, abs=0.011)

    @pytest.mark.parametrize(
        ("country", "total_erp", "crp", "spread"),
        [
            (Country.COLOMBIA, 7.08, 2.85, 1.87),
            (Country.ARGENTINA, 13.94, 9.71, 6.37),
            (Country.MEXICO, 6.69, 2.46, 1.62),
            (Country.CHILE, 5.33, 1.10, 0.72),
            (Country.BRAZIL, 7.47, 3.24, 2.13),
            (Country.PERU, 6.30, 2.07, 1.36),
            (Country.UNITED_STATES, 4.46, 0.23, 0.23),
        ],
    )
    def test_values_transcribed_from_the_january_2026_edition(self, country, total_erp, crp, spread):
        d = DEFAULTS_2026[country]
        assert (d.equity_risk_premium_pct, d.country_risk_premium_pct, d.default_spread_pct) == (
            total_erp, crp, spread,
        )

    def test_cost_of_debt_is_risk_free_plus_default_spread(self):
        for d in DEFAULTS_2026.values():
            assert d.risk_free_rate_pct == RISK_FREE_RATE_PCT
            assert d.cost_of_debt_pretax_pct == pytest.approx(RISK_FREE_RATE_PCT + d.default_spread_pct)

    @pytest.mark.parametrize("country", list(Country))
    def test_cost_of_equity_exceeds_after_tax_cost_of_debt(self, country):
        r = wacc_from_defaults(country, beta_unlevered=1.0, debt_to_total_capital_pct=30.0)
        assert r.cost_of_equity_pct > r.cost_of_debt_after_tax_pct


class TestInputValidation:
    def test_unknown_field_is_rejected(self):
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            WACCInputs(
                country=Country.COLOMBIA,
                risk_free_rate_pct=4.18,
                beta_unlevered=1.0,
                beta_levered=1.3,
                debt_to_total_capital_pct=30.0,
                cost_of_debt_pretax_pct=6.0,
                tax_rate_pct=35.0,
                equity_risk_premium_pct=7.08,
            )


class TestCurrencyConversion:
    def test_equal_inflation_leaves_the_rate_unchanged(self):
        assert convert_rate_between_currencies(10.0, 3.0, 3.0) == pytest.approx(10.0)

    def test_higher_target_inflation_raises_the_rate(self):
        # (1.10 * 1.105 / 1.025 - 1) = 18.585...%
        assert convert_rate_between_currencies(10.0, 2.5, 10.5) == pytest.approx(18.5853658, rel=1e-8)

    def test_round_trip_returns_the_original_rate(self):
        there = convert_rate_between_currencies(9.0, 2.0, 6.0)
        assert convert_rate_between_currencies(there, 6.0, 2.0) == pytest.approx(9.0)

    def test_inflation_at_or_below_minus_100_is_rejected(self):
        with pytest.raises(ValueError, match="greater than -100%"):
            convert_rate_between_currencies(10.0, -100.0, 2.0)


class TestIndexBeta:
    def test_index_with_an_unmapped_sector_raises_instead_of_returning_a_partial_sum(self):
        from src.core.valuation.industry_betas import beta_for_index_country

        with pytest.raises(ValueError, match="have no beta"):
            beta_for_index_country("AR")

    def test_index_weights_must_sum_to_one(self, tmp_path, monkeypatch):
        import json

        from src.core.valuation import industry_betas

        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "index_composition.json").write_text(
            json.dumps({"XX": {"sectors": {"Advertising": 0.5, "Apparel": 0.4}}}), encoding="utf-8"
        )
        fake_module = tmp_path / "a" / "b" / "c" / "industry_betas.py"
        fake_module.parent.mkdir(parents=True)
        monkeypatch.setattr(industry_betas, "__file__", str(fake_module))
        with pytest.raises(ValueError, match="sum to 0.900"):
            industry_betas.beta_for_index_country("XX")
