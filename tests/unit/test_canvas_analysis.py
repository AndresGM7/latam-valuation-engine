"""Evaluation of a questionnaire: metrics, simulation, sensitivity, checks and ledger."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from src.core.canvas.analysis import (
    DISCLAIMER,
    evaluate,
    market_required_return,
    survival_weighted_npv,
)
from src.core.canvas.questionnaire import (
    Role,
    WorkingCapitalTerms,
    annual_payroll,
    resolve_assumptions,
)
from src.core.canvas.simulation import owners_net_present_value, wilson_interval
from src.core.financiero import PlanInputs, WorkingCapitalPolicy, financial_plan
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

    def test_payroll_by_area_is_the_payroll_the_plan_charges(self):
        payroll = BASE.metrics["payroll_year1"]
        assert set(payroll) == {"production", "admin", "sales"}
        assert sum(payroll.values()) == pytest.approx(72_000.0)
        assert payroll == annual_payroll(Q, resolve_assumptions(Q, PACK))

    def test_business_model_fit_by_hand(self):
        # margin share 1 - 0.40 - 0.05 = 0.55 (full marks from 0.5); 4,000 units cover the 3,025.5 of break-even
        assert BASE.metrics["business_model_fit"] == {"score": 100.0, "contribution_margin": 1.0, "fixed_cost_coverage": 1.0}

    def test_business_model_fit_scores_a_thin_margin_and_short_sales(self):
        q = make_questionnaire(
            market=Q.market.model_copy(update={"penetration_year1_min": 0.01, "penetration_year1_max": 0.01}),
            offer=Q.offer.model_copy(update={"variable_cost_share": 0.70}),
        )
        metrics = evaluate(q, PACK, iterations=0).metrics
        fit = metrics["business_model_fit"]
        assert fit["contribution_margin"] == pytest.approx(0.25 / 0.5)
        assert fit["fixed_cost_coverage"] == pytest.approx(metrics["units_year1"] / metrics["break_even_units_year1"])
        assert fit["fixed_cost_coverage"] < 1.0
        assert fit["score"] == pytest.approx(50.0 * (fit["contribution_margin"] + fit["fixed_cost_coverage"]))

    def test_business_model_fit_is_zero_when_each_unit_loses_money(self):
        # 0.95 + 0.05 take the whole price; in floating point 1 - 0.95 - 0.05 is 2.8e-17, not zero.
        q = make_questionnaire(offer=Q.offer.model_copy(update={"variable_cost_share": 0.95}))
        evaluation = evaluate(q, PACK, iterations=0)
        assert evaluation.metrics["business_model_fit"] == {
            "score": 0.0, "contribution_margin": 0.0, "fixed_cost_coverage": 0.0,
        }
        assert evaluation.metrics["break_even_units_year1"] is None
        assert "no_margin_per_unit" in codes(evaluation)

    def test_business_model_fit_gives_no_coverage_without_sales_or_without_fixed_costs(self):
        no_sales = make_questionnaire(
            market=Q.market.model_copy(update={"penetration_year1_min": 0.0, "penetration_year1_max": 0.0}),
        )
        no_fixed_costs = make_questionnaire(
            assets=[], staff=[], overheads=Q.overheads.model_copy(update={"admin_monthly": 0.0, "sales_monthly": 0.0, "marketing_monthly": 0.0}),
        )
        for q in (no_sales, no_fixed_costs):
            fit = evaluate(q, PACK, iterations=0).metrics["business_model_fit"]
            assert fit["fixed_cost_coverage"] == 0.0
            assert fit["score"] == 50.0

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

    def test_owners_value_capitalises_the_years_after_the_loan_at_their_required_return(self):
        """One year, 100 of assets half borrowed at 0%, 10 of cash a year, owners require 20%.

        Cost of capital 10%: the project perpetuity is 100. The owners put in 50, pay back the 50 of
        the loan out of year 1 (10 - 50 = -40) and then receive 10 a year, worth 10 / 0.20 = 50 to them.
        """
        zero = [0.0]
        inputs = PlanInputs(
            revenue=[10.0], variable_cost=zero, production_salaries=zero, production_depreciation=zero,
            admin_salaries=zero, admin_depreciation=zero, other_admin_expenses=zero, sales_salaries=zero,
            distribution_channels=zero, communication_channels=zero, sales_depreciation=zero,
            other_sales_expenses=zero, tax_rate=zero,
            working_capital_policy=WorkingCapitalPolicy(
                receivable_days=0, receivable_share=0.0, inventory_days=0, payable_days=0, payable_share=0.0
            ),
            initial_capex=100.0, debt_share=0.5, loan_rate=0.0, cost_of_equity=0.20, terminal_growth=0.0,
        )
        plan = financial_plan(inputs)
        assert plan.wacc == pytest.approx(0.10) and plan.perpetuity == pytest.approx(100.0)
        assert plan.investor_cash_flow == pytest.approx([-50.0, -40.0])
        assert owners_net_present_value(plan, inputs) == pytest.approx(-50.0 + (-40.0 + 50.0) / 1.20)

    def test_owners_value_is_reported_for_the_central_case(self):
        expected = owners_net_present_value(BASE.plan, BASE.inputs)
        assert BASE.metrics["owners_net_present_value"] == pytest.approx(expected)
        assert "investor_irr" not in BASE.metrics

    def test_owners_required_return_must_exceed_the_growth_after_the_horizon(self):
        q = make_questionnaire(financing=Q.financing.model_copy(update={"required_return": 0.08, "loan_rate": 0.60}))
        # cost of capital 0.5 x 0.6 x 0.7 + 0.5 x 0.08 = 25% exceeds the 10% growth, the owners' 8% does not
        with pytest.raises(ValueError, match="the return the owners require"):
            evaluate(q, PACK, iterations=0)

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

    def test_flows_after_the_horizon_keep_being_weighted_by_survival(self):
        """100 a year from year 3 on, 10% discount, no growth, 80% of firms surviving each year.

        Summed term by term: year 3 counts 0.8^3 and every later year 0.8 times the one before.
        """
        plan = SimpleNamespace(
            project_flows_with_perpetuity=[-100.0, 0.0, 0.0, 100.0 + 1000.0], perpetuity=1000.0, wacc=0.10
        )
        term_by_term = -100.0 + sum(100.0 * 0.8**t / 1.10**t for t in range(3, 400))
        assert survival_weighted_npv(plan, [0.8, 0.64, 0.512], 0.0) == pytest.approx(term_by_term, rel=1e-9)
        assert term_by_term == pytest.approx(41.05, abs=0.01)

    def test_weighted_value_of_the_central_case_is_below_the_plain_one(self):
        e = evaluate(Q, self.PACK, iterations=0)
        assert e.metrics["survival_weighted_npv"] < e.metrics["net_present_value"]
        assert codes(e)["survival_of_new_firms"] == "context"

    def test_full_survival_gives_back_the_net_present_value(self):
        assert survival_weighted_npv(BASE.plan, [1.0] * 4, 0.10) == pytest.approx(BASE.plan.net_present_value)

    def test_curve_of_the_wrong_length_is_rejected(self):
        with pytest.raises(ValueError, match="one share per projected year"):
            survival_weighted_npv(BASE.plan, [0.5], 0.10)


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
        """Colombia, beta 1, half debt, the plan's 30% tax: relever, add the premium in dollars, restate at 10%."""
        defaults = DEFAULTS_2026[Country.COLOMBIA]
        assert defaults.tax_rate_pct != 30.0
        levered = 1.0 * (1 + (1 - 0.30) * 0.5 / 0.5)
        usd = defaults.risk_free_rate_pct + levered * defaults.equity_risk_premium_pct
        expected = (1 + usd / 100) * 1.10 / 1.02 - 1
        rate, basis = market_required_return(Q, resolve_assumptions(Q, PACK))
        assert rate == pytest.approx(expected, rel=1e-9)
        assert "1.00" in basis

    def test_market_required_return_without_a_loan_uses_the_unlevered_beta(self):
        defaults = DEFAULTS_2026[Country.COLOMBIA]
        expected = (1 + (defaults.risk_free_rate_pct + defaults.equity_risk_premium_pct) / 100) * 1.10 / 1.02 - 1
        rate, _ = market_required_return(Q, resolve_assumptions(Q, PACK), debt_share=0.0)
        assert rate == pytest.approx(expected, rel=1e-9)
        levered, _ = market_required_return(Q, resolve_assumptions(Q, PACK))
        assert levered > rate

    def test_the_market_check_of_a_plan_that_takes_no_loan_does_not_lever_the_beta(self):
        terms = WorkingCapitalTerms(
            credit_sales_share=0.0, receivable_days=(0, 0), credit_purchases_share=1.0,
            payable_days=(60, 60), inventory_days=(0, 0),
        )
        q = make_questionnaire(assets=[], working_capital=terms)
        e = evaluate(q, PACK, iterations=0)
        unlevered, _ = market_required_return(q, resolve_assumptions(q, PACK), debt_share=0.0)
        check = next(c for c in e.checks if c.code == "required_return_vs_market")
        assert e.metrics["debt"] == 0.0 and f"{unlevered:.1%}" in check.message

    def test_an_assumed_first_year_is_reported_when_the_calendar_matters(self):
        pack = make_pack(corporate_tax_schedule={2027: assumed(0.25, "ratio")})
        check = next(c for c in evaluate(Q, pack, iterations=0).checks if c.code == "first_year_assumed")
        assert check.level == "context" and "2027" in check.message and "tax rates" in check.message
        assert "first_year_assumed" not in codes(evaluate(make_questionnaire(first_year=2026), pack, iterations=0))
        # with the tax rate set in the questionnaire, nothing dated is left to follow the calendar
        assert "first_year_assumed" not in codes(evaluate(make_questionnaire(tax_rate=0.20), pack, iterations=0))
        both = make_pack(
            corporate_tax_schedule={2027: assumed(0.25, "ratio")},
            expected_inflation_path={2027: assumed(0.05, "ratio")},
        )
        message = next(c.message for c in evaluate(make_questionnaire(inflation=0.07), both, iterations=0).checks
                       if c.code == "first_year_assumed")
        assert "tax rates" in message and "inflation" not in message.split("reviewed")[1]
        # without a schedule or an inflation path the calendar changes nothing, so nothing is said
        assert "first_year_assumed" not in codes(BASE)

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

    def test_a_plan_with_nothing_to_finance_takes_no_loan_and_gets_no_loan_rate_check(self):
        """No assets, cash sales and suppliers paid at 60 days: the first year releases cash."""
        terms = WorkingCapitalTerms(
            credit_sales_share=0.0, receivable_days=(0, 0), credit_purchases_share=1.0,
            payable_days=(60, 60), inventory_days=(0, 0),
        )
        pack = make_pack(small_business_lending_rate=assumed(0.25, "ratio"))
        e = evaluate(make_questionnaire(assets=[], working_capital=terms), pack, iterations=0)
        assert e.metrics["initial_outlay"] < 0 and e.metrics["debt"] == 0.0
        assert e.metrics["wacc"] == pytest.approx(0.35)
        assert "loan_rate_vs_published_rate" not in codes(e)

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
        assert "growth" not in check.message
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

    def test_an_endpoint_the_questionnaire_would_reject_drops_the_row(self):
        """Required return 1.5%: two points less is negative, which no questionnaire accepts."""
        q = make_questionnaire(
            inflation=0.0, financing=Q.financing.model_copy(update={"required_return": 0.015, "debt_share": 0.0})
        )
        drivers = [row.driver for row in evaluate(q, PACK, iterations=0).sensitivity]
        assert "required return of the owners" not in drivers and "payroll" in drivers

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
        low, high = s["share_npv_positive_interval"]
        assert 0.0 <= low <= s["share_npv_positive"] <= high <= 1.0
        assert 0.0 <= s["share_owners_npv_positive"] <= 1.0
        assert p["p5"] < BASE.metrics["net_present_value"] < p["p95"]

    def test_interval_of_a_share_does_not_collapse_at_zero_or_one(self):
        low, high = wilson_interval(1, 1)
        assert high == 1.0 and low == pytest.approx(0.2065, abs=1e-3)
        low, high = wilson_interval(0, 50)
        assert low == 0.0 and 0.05 < high < 0.10
        low, high = wilson_interval(500, 1000)
        assert (low, high) == pytest.approx((0.469, 0.531), abs=1e-3)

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

    def test_tax_rows_name_the_rate_actually_applied_to_each_year(self):
        pack = make_pack(corporate_tax_schedule={2027: assumed(0.25, "ratio"), 2029: assumed(0.20, "ratio")})

        def tax_rows(**answers) -> dict[str, float]:
            ledger = evaluate(make_questionnaire(**answers), pack, iterations=0).ledger
            return {e.name: e.value for e in ledger if e.name.startswith("corporate_tax")}

        # four years from 2026: the general rate for 2026, then both scheduled rates
        assert tax_rows(first_year=2026) == {
            "corporate_tax_rate": 0.30, "corporate_tax_schedule.2027": 0.25, "corporate_tax_schedule.2029": 0.20,
        }
        # from 2030 on only the last scheduled rate applies: the general rate is not listed
        assert tax_rows(first_year=2030) == {"corporate_tax_schedule.2029": 0.20}
        # no first year: the plan starts in 2027, the year after the review
        assert tax_rows() == {"corporate_tax_schedule.2027": 0.25, "corporate_tax_schedule.2029": 0.20}
        assert tax_rows(first_year=2030, tax_rate=0.10) == {"corporate_tax_rate": 0.10}
        assert {e.name for e in evaluate(Q, make_pack(), iterations=0).ledger if e.name.startswith("corporate")} == {
            "corporate_tax_rate"
        }

    def test_inflation_rows_name_each_path_entry_used_and_the_long_run_rate(self):
        pack = make_pack(
            expected_inflation=assumed(0.04, "ratio"),
            expected_inflation_path={2027: assumed(0.20, "ratio"), 2028: assumed(0.10, "ratio")},
        )
        rows = {e.name: e.value for e in evaluate(Q, pack, iterations=0).ledger if "inflation" in e.name}
        assert rows == {
            "expected_inflation_path.2027": 0.20, "expected_inflation_path.2028": 0.10, "expected_inflation": 0.04,
        }
        overridden = {e.name: e.kind for e in evaluate(make_questionnaire(inflation=0.05), pack, iterations=0).ledger
                      if "inflation" in e.name}
        assert overridden == {"expected_inflation": "override"}

    def test_the_long_run_rate_is_listed_only_when_the_plan_uses_it(self):
        """Path to 2030, plan of 2026-2029 with its own terminal growth: the long-run rate is never used."""
        pack = make_pack(
            expected_inflation=assumed(0.04, "ratio"),
            expected_inflation_path={y: assumed(0.06, "ratio") for y in range(2026, 2031)},
        )
        path_years = {f"expected_inflation_path.{y}" for y in range(2026, 2030)}
        rows = {e.name for e in evaluate(make_questionnaire(first_year=2026, terminal_growth=0.03), pack,
                                         iterations=0).ledger if "inflation" in e.name}
        assert rows == path_years
        # the same plan without its own terminal growth takes the growth from 2030, still on the path
        rows = {e.name for e in evaluate(make_questionnaire(first_year=2026), pack, iterations=0).ledger
                if "inflation" in e.name}
        assert rows == path_years
        # starting in 2027, growth after the horizon comes from 2031, past the path: the long-run rate is used
        rows = {e.name for e in evaluate(make_questionnaire(first_year=2027), pack, iterations=0).ledger
                if "inflation" in e.name}
        assert "expected_inflation" in rows

    def test_the_tax_loss_rule_is_listed_with_its_terms(self):
        from src.core.canvas.country import TaxLossRule

        rule = TaxLossRule(years=None, cap_share=0.3, kind="assumption", note="Round numbers for the test.")
        row = next(e for e in evaluate(Q, make_pack(tax_loss_carryforward=rule), iterations=0).ledger
                   if e.name == "tax_loss_carryforward")
        assert row.value == 0.0 and "no time limit" in row.unit and "30%" in row.unit
        assert "tax_loss_carryforward" not in {e.name for e in BASE.ledger}

    def test_a_life_stated_in_the_questionnaire_leaves_the_country_default_out(self):
        assets = [a.model_copy(update={"useful_life_years": 4}) for a in Q.assets]
        names = {entry.name for entry in evaluate(make_questionnaire(assets=assets), PACK, iterations=0).ledger}
        assert not any(name.startswith("depreciation_years") for name in names)
