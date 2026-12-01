"""YPF S.A., year-end 2023 scenario: calculation tests.

The scenario produces a negative equity value. That number is the arithmetic
consequence of the scenario's assumptions (capital expenditure held flat at
USD 5,000 million against the assumed margins, and a 19% discount rate) and of
its debt, which includes lease liabilities. These
tests pin that arithmetic. They make no claim about why the market price is
higher, and they do NOT validate the scenario against any analyst: the
sell-side figures quoted in release v0.2 have not been located.

Inputs, sources and units: `data/cases/ypf_fy2023.yaml`.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.core.valuation.cases import evaluate_case, load_case

CASE = load_case("ypf_fy2023")
RESULT = evaluate_case(CASE)


class TestWACCRecalculation:
    def test_debt_is_loans_plus_leases(self):
        assert CASE.value("total_debt") == 8_190 + 666
        assert CASE.context["borrowings"].value + CASE.context["lease_liabilities"].value == 8_856

    def test_wacc_equals_hand_calculation(self):
        debt = 8_856.0
        d_v = debt / (debt + 393.312793 * 17.19)
        beta_levered = 0.876 * (1 + (1 - 0.35) * d_v / (1 - d_v))
        ke = 3.88 + beta_levered * 4.60 + 17.55  # Path B: mature ERP plus explicit CRP
        kd_after_tax = (3.88 + 13.07) * (1 - 0.35)
        assert RESULT.wacc.components["erp_path"] == "B_decomposable"
        assert RESULT.wacc.cost_of_equity_pct == pytest.approx(ke)
        assert RESULT.wacc.wacc_pct == pytest.approx(ke * (1 - d_v) + kd_after_tax * d_v)

    def test_no_fx_premium_is_added_to_a_dollar_rate(self):
        assert RESULT.wacc.components["fx_risk"] == 0.0
        assert "fx_risk_premium_pct" not in CASE.inputs


class TestDCFRecalculation:
    def test_first_two_years_have_negative_free_cash_flow(self):
        assert RESULT.fcf[0] < 0 and RESULT.fcf[1] < 0
        assert all(f > 0 for f in RESULT.fcf[2:])

    def test_auto_method_is_two_stage_when_a_cash_flow_is_negative(self):
        assert RESULT.dcf.method == "two_stage"

    def test_value_per_share_equals_independent_dcf(self):
        years = np.arange(1, 6)
        revenue = 17_311 * 1.08**years
        previous = np.concatenate(([17_311.0], revenue[:-1]))
        nopat = revenue * (0.32 - 0.11) * (1 - 0.35)
        fcf = nopat + revenue * 0.11 - 5_000 - (revenue - previous) * 0.015
        w = RESULT.wacc.wacc_pct / 100
        explicit = float(np.sum(fcf / (1 + w) ** years))
        # two_stage: terminal cash flow is the mean of the positive explicit cash flows
        terminal = fcf[fcf > 0].mean() * 1.03 / (w - 0.03) / (1 + w) ** 5
        equity = explicit + terminal - (8_856 - 1_123) - 102  # net debt, then minorities at book value
        assert RESULT.value_per_share == pytest.approx(equity / 393.312793)

    def test_equity_is_negative_because_enterprise_value_is_below_net_debt(self):
        net_debt = CASE.value("total_debt") - CASE.value("cash")
        assert 0 < RESULT.dcf.enterprise_value < net_debt
        assert RESULT.dcf.equity_value == pytest.approx(RESULT.dcf.enterprise_value - net_debt)

    def test_sign_of_the_result_depends_on_the_capex_assumption(self):
        """With capex of USD 4,000 million instead of 5,000 the same scenario is positive."""
        lower_capex = CASE.model_copy(deep=True)
        lower_capex.inputs["capex_annual"].value = 4_000
        assert RESULT.value_per_share < 0 < evaluate_case(lower_capex).value_per_share


class TestRegressionPins:
    """Engine outputs for this scenario. A change here must be explained in the changelog."""

    def test_headline_outputs(self):
        assert RESULT.wacc.wacc_pct == pytest.approx(18.76, abs=0.005)
        assert RESULT.value_per_share == pytest.approx(-12.45, abs=0.005)


class TestPendingAndUnverified:
    def test_one_ads_is_one_class_d_share_so_the_ads_price_prices_every_share(self):
        ratio = CASE.context["shares_per_ads"]
        assert (ratio.value, ratio.kind, ratio.status) == (1, "fact", "verified")
        assert CASE.inputs["price_per_share"].status == "verified"
        assert CASE.accepted_pending_inputs == []
        assert RESULT.market_cap == pytest.approx(393.312793 * 17.19)
        assert RESULT.value_per_ads == RESULT.value_per_share

    def test_references_are_in_usd_per_ads(self):
        assert "per ADS" in CASE.references["sellside_target_price"].unit
        assert CASE.context["broker_target_ubs"].value == 18.00

    def test_sellside_figures_are_flagged_and_unused(self):
        assert {d.kind for d in CASE.references.values()} == {"unverified_reference"}
        without = CASE.model_copy(update={"references": {}})
        assert evaluate_case(without).value_per_share == RESULT.value_per_share
