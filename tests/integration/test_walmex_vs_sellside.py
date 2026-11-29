"""Wal-Mart de México (WALMEX), year-end 2023 scenario: calculation tests.

Cash flows are in Mexican pesos, so the U.S. dollar discount rate is restated
in pesos with the inflation differential. These tests recompute each step with
plain arithmetic. They do NOT validate the scenario against any analyst: the
sell-side figures quoted in release v0.2 were described there as estimates and
no report has been located.

Inputs, sources and units: `data/cases/walmex_fy2023.yaml`.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.core.valuation.cases import evaluate_case, load_case

CASE = load_case("walmex_fy2023")
RESULT = evaluate_case(CASE)


class TestSourcedFigures:
    def test_figures_match_the_annual_report(self):
        """Values read from the 2023 annual report (page numbers in the case file)."""
        assert CASE.value("revenue_base") == 886_523
        assert CASE.context["ebitda_fy2023"].value == 93_853
        assert CASE.context["net_income_fy2023"].value == 51_590
        assert CASE.value("capex_annual") == 28_792
        assert CASE.value("shares_outstanding_m") == pytest.approx(17_446.322177)

    def test_margins_are_the_reported_ratios(self):
        assert CASE.value("ebitda_margin_pct") == pytest.approx(93_853 / 886_523 * 100, abs=0.005)
        assert CASE.value("da_pct_of_revenue") == pytest.approx(20_577.439 / 886_523 * 100, abs=0.005)

    def test_net_debt_is_lease_liabilities_minus_cash(self):
        assert CASE.value("total_debt") == pytest.approx(4_312.123 + 70_941.673)
        assert CASE.value("total_debt") - CASE.value("cash") == pytest.approx(34_584.811)


class TestDiscountRate:
    def test_dollar_wacc_equals_hand_calculation(self):
        debt = CASE.value("total_debt")
        d_v = debt / (debt + 17_446.322177 * 71.39)
        beta_levered = 0.943 * (1 + (1 - 0.30) * d_v / (1 - d_v))
        ke = 3.88 + beta_levered * 7.38
        kd_after_tax = (3.88 + 2.07) * (1 - 0.30)
        assert RESULT.wacc.wacc_pct == pytest.approx(ke * (1 - d_v) + kd_after_tax * d_v)

    def test_rate_is_restated_in_pesos_with_the_inflation_differential(self):
        expected = ((1 + RESULT.wacc.wacc_pct / 100) * 1.03 / 1.02 - 1) * 100
        assert RESULT.discount_rate_pct == pytest.approx(expected)
        assert RESULT.discount_rate_pct > RESULT.wacc.wacc_pct

    def test_terminal_growth_is_below_the_peso_risk_free_equivalent(self):
        risk_free_mxn = (1.0388 * 1.03 / 1.02 - 1) * 100
        assert CASE.value("terminal_growth_pct") < risk_free_mxn


class TestDCFRecalculation:
    def test_all_cash_flows_positive_and_method_is_gordon_growth(self):
        assert all(f > 0 for f in RESULT.fcf)
        assert RESULT.dcf.method == "gordon_growth"

    def test_value_per_share_equals_independent_dcf(self):
        years = np.arange(1, 6)
        revenue = 886_523 * 1.07**years
        previous = np.concatenate(([886_523.0], revenue[:-1]))
        nopat = revenue * (0.1059 - 0.0232) * (1 - 0.30)
        fcf = nopat + revenue * 0.0232 - 28_792 - (revenue - previous) * 0.01
        r = RESULT.discount_rate_pct / 100
        explicit = float(np.sum(fcf / (1 + r) ** years))
        terminal = fcf[-1] * 1.035 / (r - 0.035) / (1 + r) ** 5
        equity = explicit + terminal - (CASE.value("total_debt") - CASE.value("cash"))
        assert RESULT.value_per_share == pytest.approx(equity / 17_446.322177)


class TestRegressionPins:
    """Engine outputs for this scenario. A change here must be explained in the changelog."""

    def test_headline_outputs(self):
        assert RESULT.wacc.wacc_pct == pytest.approx(10.74, abs=0.005)
        assert RESULT.discount_rate_pct == pytest.approx(11.82, abs=0.005)
        assert RESULT.value_per_share == pytest.approx(39.02, abs=0.005)


class TestUnverifiedReferences:
    def test_sellside_figures_are_flagged_and_unused(self):
        assert {d.kind for d in CASE.references.values()} == {"unverified_reference"}
        without = CASE.model_copy(update={"references": {}})
        assert evaluate_case(without).value_per_share == RESULT.value_per_share
