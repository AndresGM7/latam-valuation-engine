"""Evaluation of a questionnaire: metrics, simulation, sensitivity, checks and ledger."""

from __future__ import annotations

import json

import pytest

from src.core.canvas.analysis import (
    DISCLAIMER,
    evaluate,
    market_required_return,
    survival_weighted_npv,
)
from src.core.canvas.questionnaire import Role, resolve_assumptions
from src.core.financiero import financial_plan
from src.core.valuation.irr import net_present_value
from src.core.valuation.wacc import DEFAULTS_2026, Country

from .canvas_fixtures import assumed, make_pack, make_questionnaire

PACK = make_pack()
Q = make_questionnaire()
BASE = evaluate(Q, PACK, iterations=300, seed=5)


def codes(evaluation) -> dict[str, str]:
    return {c.code: c.level for c in evaluation.checks}


class TestMetrics:
    def test_central_plan_is_the_chain_run_on_the_central_inputs(self):
        assert BASE.plan == financial_plan(BASE.inputs)
        assert BASE.metrics["net_present_value"] == BASE.plan.net_present_value
        assert BASE.units == pytest.approx([4000.0, 4800.0, 5000.0, 5000.0])

    def test_break_even_units_by_hand(self):
        # fixed costs of year 1: payroll 72,000 + depreciation 1,600 + overheads 6,000 + 1,200 + 2,400
        # margin per unit: 50 x (1 - 0.40 - 0.05)
        assert BASE.metrics["unit_margin_year1"] == pytest.approx(27.5)
        assert BASE.metrics["break_even_units_year1"] == pytest.approx(83_200.0 / 27.5)
        assert BASE.metrics["units_per_day_year1"] == pytest.approx(4000.0 / 360)

    def test_payback_and_peak_funding_need_follow_the_cumulative_cash_flow(self):
        flows = BASE.plan.cash_flow.free_cash_flow
        cumulative = [sum(flows[: k + 1]) for k in range(len(flows))]
        first = next((year for year, c in enumerate(cumulative) if year > 0 and c >= 0), None)
        assert BASE.metrics["payback_year"] == first
        assert BASE.metrics["peak_funding_need"] == pytest.approx(-min(min(cumulative), 0.0))
        assert BASE.metrics["initial_outlay"] == pytest.approx(-flows[0])

    def test_a_first_year_loss_makes_the_funding_need_exceed_the_initial_outlay(self):
        q = make_questionnaire(overheads=Q.overheads.model_copy(update={"admin_monthly": 4_000.0}))
        e = evaluate(q, PACK, iterations=0)
        assert e.plan.cash_flow.free_cash_flow[1] < 0
        assert e.metrics["peak_funding_need"] > e.metrics["initial_outlay"]

    def test_terminal_value_share_is_the_perpetuity_over_the_present_value_of_the_inflows(self):
        plan = BASE.plan
        expected = plan.perpetuity / (1 + plan.wacc) ** 4 / (plan.net_present_value - plan.cash_flow.free_cash_flow[0])
        assert BASE.metrics["terminal_value_share"] == pytest.approx(expected)
        assert 0 < expected < 1

    def test_equity_value_discounts_the_owners_flows_at_their_required_return(self):
        expected = net_present_value(0.35, BASE.plan.investor_flows_with_perpetuity)
        assert BASE.metrics["equity_net_present_value"] == pytest.approx(expected)

    def test_operating_margin_of_the_last_year(self):
        expected = BASE.plan.statement.operating_profit[-1] / BASE.inputs.revenue[-1]
        assert BASE.metrics["operating_margin_last_year"] == pytest.approx(expected)


class TestSurvival:
    PACK = make_pack(survival={1: assumed(0.8, "share"), 3: assumed(0.5, "share")})

    def test_curve_interpolates_at_a_constant_yearly_rate_and_extends_the_last_one(self):
        rate = (0.5 / 0.8) ** 0.5
        assert self.PACK.survival_curve(4) == pytest.approx([0.8, 0.8 * rate, 0.5, 0.5 * rate])

    def test_no_data_no_curve_and_no_weighted_value(self):
        assert PACK.survival_curve(4) is None
        assert BASE.metrics["survival_weighted_npv"] is None
        assert "survival_of_new_firms" not in codes(BASE)

    def test_weighted_value_scales_each_year_by_the_share_alive(self):
        e = evaluate(Q, self.PACK, iterations=0)
        flows, wacc = e.plan.project_flows_with_perpetuity, e.plan.wacc
        curve = self.PACK.survival_curve(4)
        expected = flows[0] + sum(s * f / (1 + wacc) ** t for t, (s, f) in enumerate(zip(curve, flows[1:], strict=True), 1))
        assert e.metrics["survival_weighted_npv"] == pytest.approx(expected)
        assert e.metrics["survival_weighted_npv"] < e.metrics["net_present_value"]
        assert codes(e)["survival_of_new_firms"] == "context"

    def test_full_survival_gives_back_the_net_present_value(self):
        assert survival_weighted_npv(BASE.plan, [1.0] * 4) == pytest.approx(BASE.plan.net_present_value)

    def test_curve_of_the_wrong_length_is_rejected(self):
        with pytest.raises(ValueError, match="one share per projected year"):
            survival_weighted_npv(BASE.plan, [0.5])


class TestChecks:
    def test_base_case_reports_break_even_and_missing_capacity_as_context(self):
        found = codes(BASE)
        assert found["break_even"] == "context"
        assert found["capacity_not_stated"] == "context"
        assert "salary_below_minimum_wage" not in found

    def test_a_salary_under_the_minimum_wage_is_noticed_and_names_the_role(self):
        staff = [*Q.staff, Role(title="helper", area="sales", headcount=1, monthly_salary=900.0)]
        e = evaluate(make_questionnaire(staff=staff), PACK, iterations=0)
        check = next(c for c in e.checks if c.code == "salary_below_minimum_wage")
        assert check.level == "notice" and "helper" in check.message and "baker" not in check.message

    def test_a_role_with_no_headcount_is_not_reported(self):
        staff = [*Q.staff, Role(title="helper", area="sales", headcount=0, monthly_salary=900.0)]
        assert "salary_below_minimum_wage" not in codes(evaluate(make_questionnaire(staff=staff), PACK, iterations=0))

    def test_market_required_return_by_hand(self):
        """Colombia, beta 1, half debt: relever, add the premium in dollars, restate at 10% inflation."""
        defaults = DEFAULTS_2026[Country.COLOMBIA]
        levered = 1.0 * (1 + (1 - defaults.tax_rate_pct / 100) * 0.5 / 0.5)
        usd = defaults.risk_free_rate_pct + levered * defaults.equity_risk_premium_pct
        expected = (1 + usd / 100) * 1.10 / 1.02 - 1
        rate, basis = market_required_return(Q, resolve_assumptions(Q, PACK))
        assert rate == pytest.approx(expected, rel=1e-9)
        assert "1.00" in basis

    def test_required_return_below_the_market_reference_is_noticed(self):
        low = make_questionnaire(financing=Q.financing.model_copy(update={"required_return": 0.20}))
        assert codes(evaluate(low, PACK, iterations=0))["required_return_vs_market"] == "notice"
        assert codes(BASE)["required_return_vs_market"] == "context"

    def test_country_without_a_premium_on_file_has_no_market_reference(self):
        q = make_questionnaire(country="UY")
        assert market_required_return(q, resolve_assumptions(q, PACK)) is None

    def test_loan_rate_is_compared_with_the_published_rate_only_when_there_is_one_and_a_loan(self):
        pack = make_pack(small_business_lending_rate=assumed(0.25, "ratio"))
        assert codes(evaluate(Q, pack, iterations=0))["loan_rate_vs_published_rate"] == "notice"
        dearer = make_questionnaire(financing=Q.financing.model_copy(update={"loan_rate": 0.30}))
        assert codes(evaluate(dearer, pack, iterations=0))["loan_rate_vs_published_rate"] == "context"
        no_debt = make_questionnaire(financing=Q.financing.model_copy(update={"debt_share": 0.0}))
        assert "loan_rate_vs_published_rate" not in codes(evaluate(no_debt, pack, iterations=0))
        assert "loan_rate_vs_published_rate" not in codes(BASE)

    def test_value_mostly_after_the_horizon_is_noticed_above_three_quarters(self):
        assert BASE.metrics["terminal_value_share"] < 0.75
        assert "value_mostly_after_the_horizon" not in codes(BASE)
        patient = make_questionnaire(financing=Q.financing.model_copy(update={"required_return": 0.16, "debt_share": 0.0}))
        e = evaluate(patient, PACK, iterations=0)
        assert e.metrics["terminal_value_share"] > 0.75
        assert codes(e)["value_mostly_after_the_horizon"] == "notice"

    def test_break_even_beyond_the_ceiling_is_noticed(self):
        heavy = make_questionnaire(overheads=Q.overheads.model_copy(update={"admin_monthly": 10_000.0}))
        e = evaluate(heavy, PACK, iterations=0)
        assert e.metrics["break_even_units_year1"] > 5000
        assert codes(e)["break_even_above_ceiling"] == "notice"
        assert "break_even" not in codes(e)

    def test_capacity_lowers_the_ceiling_used_for_break_even(self):
        tight = make_questionnaire(market=Q.market.model_copy(update={"capacity_units_per_year": 3_000.0}))
        found = codes(evaluate(tight, PACK, iterations=0))
        assert found["break_even_above_ceiling"] == "notice"
        assert found["capacity_binds"] == "context"
        assert "capacity_not_stated" not in found

    def test_no_margin_per_unit_is_noticed(self):
        thin = make_questionnaire(offer=Q.offer.model_copy(update={"variable_cost_share": 0.96}))
        e = evaluate(thin, PACK, iterations=0)
        assert e.metrics["break_even_units_year1"] is None
        assert codes(e)["no_margin_per_unit"] == "notice"

    def test_operating_margin_is_compared_with_listed_companies_of_the_industry_given(self):
        from src.core.canvas.analysis import industry_margins

        reference = industry_margins()["industries"]["Restaurant/Dining"]
        assert reference["firms"] == 184 and reference["operating_margin"] == pytest.approx(0.0416669, rel=1e-5)
        e = evaluate(make_questionnaire(industry="Restaurant/Dining"), PACK, iterations=0)
        check = next(c for c in e.checks if c.code == "operating_margin_vs_listed_companies")
        assert e.metrics["operating_margin_last_year"] > reference["operating_margin"]
        assert check.level == "notice" and "4.2%" in check.message and "184 listed companies" in check.message
        assert "operating_margin_vs_listed_companies" not in codes(BASE)

    def test_a_margin_under_that_of_listed_companies_is_context(self):
        thin = make_questionnaire(
            industry="Restaurant/Dining", offer=Q.offer.model_copy(update={"variable_cost_share": 0.60})
        )
        e = evaluate(thin, PACK, iterations=0)
        assert e.metrics["operating_margin_last_year"] < 0.0416
        assert codes(e)["operating_margin_vs_listed_companies"] == "context"

    def test_assumed_inflation_is_set_against_the_latest_reading_when_they_differ(self):
        pack = make_pack(latest_inflation=assumed(0.16, "ratio"))
        check = next(c for c in evaluate(Q, pack, iterations=0).checks if c.code == "inflation_assumed_vs_latest")
        assert check.level == "context" and "10.0%" in check.message and "16.0%" in check.message
        same = make_pack(latest_inflation=assumed(0.102, "ratio"))
        assert "inflation_assumed_vs_latest" not in codes(evaluate(Q, same, iterations=0))
        assert "inflation_assumed_vs_latest" not in codes(BASE)

    def test_first_year_sales_are_compared_with_the_reference_asked_for(self):
        pack = make_pack(sales_per_business={"bakeries": assumed(50_000.0, "TST/year")})
        e = evaluate(make_questionnaire(reference_sector="bakeries"), pack, iterations=0)
        check = next(c for c in e.checks if c.code == "first_year_sales_vs_comparable_businesses")
        assert check.level == "context" and "4.0 times" in check.message
        assert "first_year_sales_vs_comparable_businesses" not in codes(evaluate(Q, pack, iterations=0))

    def test_unknown_reference_sector_is_an_error_that_lists_the_available_ones(self):
        pack = make_pack(sales_per_business={"bakeries": assumed(50_000.0, "TST/year")})
        with pytest.raises(ValueError, match=r"available: \['bakeries'\]"):
            evaluate(make_questionnaire(reference_sector="cafes"), pack, iterations=0)


class TestSensitivity:
    ROWS = {row.driver: row for row in BASE.sensitivity}

    def test_rows_are_sorted_by_the_size_of_the_swing(self):
        swings = [row.swing for row in BASE.sensitivity]
        assert swings == sorted(swings, reverse=True)
        assert len(swings) == 6

    def test_direction_of_each_driver(self):
        up = ("first-year penetration", "price")
        down = ("variable cost share", "payroll", "required return of the owners")
        assert all(self.ROWS[d].npv_high > self.ROWS[d].npv_low for d in up)
        assert all(self.ROWS[d].npv_high < self.ROWS[d].npv_low for d in down)

    def test_price_row_is_the_plan_at_the_two_ends_of_the_band(self):
        from dataclasses import replace

        from src.core.canvas.questionnaire import central_draws, plan_inputs

        draws = replace(central_draws(Q), price_factor=[1.10] * 4)
        expected = financial_plan(plan_inputs(Q, PACK, draws)).net_present_value
        assert self.ROWS["price"].npv_high == pytest.approx(expected)
        assert (self.ROWS["price"].low, self.ROWS["price"].high) == ("-10%", "+10%")

    def test_a_driver_that_does_not_move_the_value_is_left_out(self):
        fixed_price = make_questionnaire(offer=Q.offer.model_copy(update={"price_uncertainty": 0.0}))
        drivers = [row.driver for row in evaluate(fixed_price, PACK, iterations=0).sensitivity]
        assert "price" not in drivers and "payroll" in drivers

    def test_a_driver_whose_low_value_leaves_no_finite_value_is_left_out(self):
        """Required return 11.5%, no debt, 10% growth: two points less is no longer above the growth rate."""
        q = make_questionnaire(financing=Q.financing.model_copy(update={"required_return": 0.115, "debt_share": 0.0}))
        drivers = [row.driver for row in evaluate(q, PACK, iterations=0).sensitivity]
        assert "required return of the owners" not in drivers and "price" in drivers


class TestSimulationAndOutput:
    def test_same_seed_same_summary_and_a_different_seed_differs(self):
        assert evaluate(Q, PACK, iterations=300, seed=5).simulation == BASE.simulation
        assert evaluate(Q, PACK, iterations=300, seed=6).simulation != BASE.simulation

    def test_summary_is_coherent(self):
        s = BASE.simulation
        p = s["npv_percentiles"]
        assert s["iterations"] == 300
        assert p["p5"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p95"]
        assert 0.0 <= s["share_npv_positive"] <= 1.0 and 0.0 <= s["share_equity_npv_positive"] <= 1.0
        assert p["p5"] < BASE.metrics["net_present_value"] < p["p95"]

    def test_zero_iterations_skips_the_simulation(self):
        assert evaluate(Q, PACK, iterations=0).simulation is None

    def test_output_is_json_and_carries_the_disclaimer(self):
        payload = json.loads(json.dumps(BASE.to_dict()))
        assert payload["disclaimer"] == DISCLAIMER
        assert "not an appraisal" in DISCLAIMER
        assert payload["currency"] == "TST"
        assert len(payload["yearly"]["free_cash_flow"]) == 5 and len(payload["yearly"]["revenue"]) == 4
        assert payload["sensitivity"][0]["swing"] >= payload["sensitivity"][-1]["swing"]


class TestLedger:
    def test_lists_the_country_parameters_used_with_their_kind_and_note(self):
        ledger = {entry.name: entry for entry in BASE.ledger}
        assert set(ledger) == {
            "expected_inflation", "corporate_tax_rate", "employer_cost_factor", "minimum_wage_monthly",
            "depreciation_years.computers", "depreciation_years.machinery", "terminal_growth",
        }
        assert ledger["expected_inflation"].value == 0.10 and ledger["expected_inflation"].kind == "assumption"
        assert ledger["terminal_growth"].value == 0.10 and "grows with prices" in ledger["terminal_growth"].note

    def test_overrides_are_marked_and_keep_the_country_default_in_the_note(self):
        e = evaluate(make_questionnaire(inflation=0.04, terminal_growth=0.02), PACK, iterations=0)
        ledger = {entry.name: entry for entry in e.ledger}
        assert (ledger["expected_inflation"].kind, ledger["expected_inflation"].value) == ("override", 0.04)
        assert "0.1" in ledger["expected_inflation"].note
        assert (ledger["terminal_growth"].kind, ledger["terminal_growth"].value) == ("override", 0.02)
        assert ledger["corporate_tax_rate"].kind == "assumption"

    def test_a_life_stated_in_the_questionnaire_leaves_the_country_default_out(self):
        assets = [a.model_copy(update={"useful_life_years": 4}) for a in Q.assets]
        names = {entry.name for entry in evaluate(make_questionnaire(assets=assets), PACK, iterations=0).ledger}
        assert not any(name.startswith("depreciation_years") for name in names)
