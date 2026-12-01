"""Ecopetrol S.A., year-end 2023 scenario: calculation tests.

These tests check that the engine computes what the case file says, by
recomputing each step with plain arithmetic. They do NOT validate the scenario
against any analyst: the sell-side figures quoted in release v0.2 have not been
located and are carried in the case file as unverified references only.

Inputs, sources and units: `data/cases/ecopetrol_fy2023.yaml`.
"""

from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from src.core.valuation import Country
from src.core.valuation.cases import evaluate_case, load_case
from src.core.valuation.wacc import WACCInputs

CASE = load_case("ecopetrol_fy2023")
RESULT = evaluate_case(CASE)


class TestUnits:
    def test_market_cap_prices_ordinary_shares_with_the_ordinary_share_price(self):
        shares_m = 41_116.69469  # Form 20-F, ordinary shares outstanding, millions
        price_usd = 2_340.0 / 3_822.05  # BVC close in COP at the TRM of the same day
        assert RESULT.market_cap == pytest.approx(shares_m * price_usd)

    def test_ads_ratio_is_read_on_a_filing_and_corroborated_by_prices(self):
        """One ADS = 20 ordinary shares (Form 20-F cover). Prices should imply about the same.

        The band is 19 to 21: the two markets close at different times and the
        ADS trades at a small premium or discount to the local share.
        """
        ratio = CASE.context["shares_per_ads"]
        assert (ratio.value, ratio.kind, ratio.status) == (20, "fact", "verified")
        ads_usd = CASE.context["ads_price_usd"].value
        implied = ads_usd * CASE.value("fx_cop_per_usd_2023_12_29") / CASE.inputs["price_per_share"].value
        assert 19.0 < implied < 21.0

    def test_value_per_ads_is_twenty_ordinary_shares(self):
        """Equity over the number of ADS the ordinary shares make up: 41,116.69 M / 20 = 2,055.83 M."""
        ads_m = 41_116.69469 / 20
        assert RESULT.value_per_ads == pytest.approx(RESULT.equity_value_to_shareholders / ads_m, rel=1e-12)
        assert RESULT.value_per_ads == pytest.approx(20 * RESULT.value_per_share, rel=1e-12)

    def test_references_in_usd_per_ads_are_compared_with_the_value_per_ads(self):
        """A target per ADS must never be set against the value per ordinary share (20 times smaller)."""
        target = CASE.references["sellside_target_price"]
        assert "per ADS" in target.unit and target.kind == "unverified_reference"
        assert CASE.context["broker_target_ubs"].unit == "USD per ADS"
        gap_same_unit = RESULT.value_per_ads / target.value - 1
        gap_wrong_unit = RESULT.value_per_share / target.value - 1
        assert -0.5 < gap_same_unit < 0.5 and gap_wrong_unit < -0.9

    def test_flow_and_stock_items_use_their_own_exchange_rate(self):
        assert CASE.value("revenue_base") == pytest.approx(143_189_602 / 4_325.0501)
        assert CASE.value("total_debt") == pytest.approx(105_815_527 / 3_822.05)
        assert CASE.value("cash") == pytest.approx(12_336_115 / 3_822.05)


class TestWACCRecalculation:
    def test_capital_structure_at_market_values(self):
        debt = CASE.value("total_debt")
        assert RESULT.debt_to_total_capital_pct == pytest.approx(debt / (debt + RESULT.market_cap) * 100)

    def test_wacc_equals_hand_calculation(self):
        d_v = RESULT.debt_to_total_capital_pct / 100
        beta_levered = 0.876 * (1 + (1 - 0.35) * d_v / (1 - d_v))
        ke = 3.88 + beta_levered * 7.38  # Path A: total ERP, no separate CRP
        kd_after_tax = (3.88 + 2.07) * (1 - 0.35)
        assert RESULT.wacc.cost_of_equity_pct == pytest.approx(ke)
        assert RESULT.wacc.wacc_pct == pytest.approx(ke * (1 - d_v) + kd_after_tax * d_v)

    def test_unsupported_wacc_input_is_rejected(self):
        """Release v0.2 passed `beta_levered`, which the model silently dropped."""
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            WACCInputs(
                country=Country.COLOMBIA,
                risk_free_rate_pct=3.88,
                beta_unlevered=0.876,
                beta_levered=1.5,
                cost_of_debt_pretax_pct=5.95,
                tax_rate_pct=35.0,
                debt_to_total_capital_pct=50.0,
                equity_risk_premium_pct=7.38,
            )


class TestDCFRecalculation:
    def test_value_per_share_equals_independent_dcf(self):
        years = np.arange(1, 6)
        revenue = CASE.value("revenue_base") * 1.03**years
        previous = np.concatenate(([CASE.value("revenue_base")], revenue[:-1]))
        nopat = revenue * (0.336 - 0.12) * (1 - 0.35)
        fcf = nopat + revenue * 0.12 - 5_500 - (revenue - previous) * 0.01
        w = RESULT.wacc.wacc_pct / 100
        explicit = float(np.sum(fcf / (1 + w) ** years))
        terminal = fcf[-1] * 1.025 / (w - 0.025) / (1 + w) ** 5
        net_debt = (105_815_527 - 12_336_115) / 3_822.05
        minorities = 24_545_853 / 3_822.05  # non-controlling interests at book value
        equity = explicit + terminal - net_debt - minorities
        assert RESULT.dcf.method == "gordon_growth"
        assert RESULT.value_per_share == pytest.approx(equity / 41_116.69469)

    def test_minority_interests_are_deducted_in_the_bridge(self):
        assert RESULT.non_controlling_interests == pytest.approx(24_545_853 / 3_822.05)
        assert RESULT.equity_value_to_shareholders == pytest.approx(
            RESULT.dcf.equity_value - RESULT.non_controlling_interests
        )

    def test_terminal_growth_is_below_the_risk_free_rate(self):
        assert CASE.value("terminal_growth_pct") < CASE.value("risk_free_rate_pct")


class TestRegressionPins:
    """Engine outputs for this scenario. A change here must be explained in the changelog."""

    def test_headline_outputs(self):
        assert RESULT.wacc.wacc_pct == pytest.approx(9.15, abs=0.005)
        assert RESULT.value_per_share == pytest.approx(0.698, abs=0.0005)
        assert RESULT.value_per_ads == pytest.approx(13.96, abs=0.01)
        assert RESULT.terminal_value_share_of_ev == pytest.approx(0.748, abs=0.0005)


class TestUnverifiedReferences:
    def test_sellside_figures_are_flagged_and_unused(self):
        assert {d.kind for d in CASE.references.values()} == {"unverified_reference"}
        without = CASE.model_copy(update={"references": {}})
        assert evaluate_case(without).value_per_share == RESULT.value_per_share
