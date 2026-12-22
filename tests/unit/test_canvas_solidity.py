"""The solidity views: loan, cost structure, value over time, ratios and inflation scenarios."""

from __future__ import annotations

import pytest

from src.core.canvas.analysis import evaluate
from src.core.canvas.questionnaire import Financing, central_draws, plan_inputs

from .canvas_fixtures import make_pack, make_questionnaire

PACK = make_pack()
Q = make_questionnaire()
E = evaluate(Q, PACK, iterations=0)
S = E.solidity


class TestLoan:
    def test_each_payment_is_interest_plus_capital_and_the_balance_falls_by_the_capital(self):
        loan = S["loan"]
        for t in range(4):
            assert loan["payment"][t] == pytest.approx(loan["interest"][t] + loan["principal"][t])
            assert loan["balance"][t + 1] == pytest.approx(loan["balance"][t] - loan["principal"][t])

    def test_the_loan_is_repaid_at_the_end_of_the_horizon_and_the_capital_adds_up_to_the_loan(self):
        loan = S["loan"]
        assert loan["balance"][0] == pytest.approx(E.plan.debt)
        assert loan["balance"][-1] == pytest.approx(0.0, abs=1e-6)
        assert sum(loan["principal"]) == pytest.approx(E.plan.debt)

    def test_a_business_without_debt_has_no_loan_lines_and_no_coverage_ratios(self):
        e = evaluate(make_questionnaire(financing=Financing(debt_share=0.0, loan_rate=0.2, required_return=0.35)), PACK, iterations=0)
        assert sum(e.solidity["loan"]["payment"]) == 0.0
        assert all(x is None for x in e.solidity["ratios"]["interest_coverage"])
        assert all(x is None for x in e.solidity["ratios"]["debt_service_coverage"])


class TestCosts:
    def test_the_lines_of_each_year_add_up_to_the_sales_less_the_net_income(self):
        c = S["costs"]
        for t in range(4):
            spent = sum(c[k][t] for k in c if k != "net_income")
            assert E.inputs.revenue[t] - spent == pytest.approx(c["net_income"][t])


class TestValue:
    def test_the_value_today_is_the_net_present_value_plus_the_initial_outlay(self):
        v = S["value"]
        assert v["business"][0] == pytest.approx(E.plan.net_present_value - E.plan.cash_flow.free_cash_flow[0])

    def test_the_value_at_the_horizon_is_the_perpetuity(self):
        assert S["value"]["business"][-1] == pytest.approx(E.plan.perpetuity)

    def test_real_value_is_the_nominal_value_in_prices_of_year_one(self):
        v = S["value"]
        for t in range(5):
            assert v["business_real"][t] == pytest.approx(v["business"][t] / v["price_index"][t])

    def test_the_value_for_the_owners_is_the_business_less_the_debt_still_owed(self):
        v, loan = S["value"], S["loan"]
        for t in range(5):
            assert v["owners"][t] == pytest.approx(v["business"][t] - loan["balance"][t])

    def test_each_year_the_value_follows_the_previous_one_less_the_flow_plus_the_return(self):
        v, w = S["value"]["business"], E.plan.wacc
        flows = list(E.plan.cash_flow.free_cash_flow)
        flows[-1] = E.plan.project_flows_with_perpetuity[-1] - E.plan.perpetuity
        for t in range(4):
            assert v[t + 1] == pytest.approx(v[t] * (1 + w) - flows[t + 1])


class TestRatios:
    def test_margins_are_profits_over_sales(self):
        r, s = S["ratios"], E.plan.statement
        for t in range(4):
            assert r["gross_margin"][t] == pytest.approx(s.gross_profit[t] / E.inputs.revenue[t])
            assert r["operating_margin"][t] == pytest.approx(s.operating_profit[t] / E.inputs.revenue[t])
            assert r["net_margin"][t] == pytest.approx(s.net_income[t] / E.inputs.revenue[t])

    def test_interest_coverage_divides_operating_profit_by_interest(self):
        r, s = S["ratios"], E.plan.statement
        for t in range(4):
            assert r["interest_coverage"][t] == pytest.approx(s.operating_profit[t] / s.interest[t])

    def test_cash_for_the_loan_is_profit_plus_depreciation_less_actual_taxes_and_working_capital(self):
        s, flow, wc = E.plan.statement, E.plan.cash_flow, E.plan.working_capital
        depreciation = [
            p + a + v
            for p, a, v in zip(
                E.inputs.production_depreciation, E.inputs.admin_depreciation, E.inputs.sales_depreciation, strict=True
            )
        ]
        for t in range(4):
            increment = flow.working_capital_increment[t + 1]
            if t == 3:
                increment = E.inputs.terminal_growth * wc.net_working_capital[-1]
            cash = s.operating_profit[t] + depreciation[t] - s.taxes[t] - increment
            assert S["ratios"]["debt_service_coverage"][t] == pytest.approx(cash / S["loan"]["payment"][t])

    def test_the_last_year_does_not_count_the_recovery_of_working_capital(self):
        flow = E.plan.cash_flow
        assert flow.working_capital_increment[-1] < 0
        stated = S["ratios"]["debt_service_coverage"][-1]
        with_recovery = flow.operating_cash_flow[-1] / S["loan"]["payment"][-1]
        assert stated < with_recovery

    def test_a_year_without_sales_has_no_margin(self):
        q = make_questionnaire(horizon_years=4)
        market = q.market.model_copy(update={"penetration_year1_min": 0.0, "penetration_year1_max": 0.0})
        e = evaluate(q.model_copy(update={"market": market}), PACK, iterations=0)
        assert e.solidity["ratios"]["gross_margin"][0] is None


class TestInflation:
    def test_a_shift_of_zero_is_the_central_case(self):
        rows = {round(r["shift"], 2): r for r in S["inflation"]}
        assert rows[0.0]["npv_rates_as_stated"] == pytest.approx(E.plan.net_present_value)
        assert rows[0.0]["npv_rates_adjusted"] == pytest.approx(E.plan.net_present_value)

    def test_the_shift_moves_every_year_by_the_same_points(self):
        base = plan_inputs(Q, PACK, central_draws(Q)).inflation
        moved = plan_inputs(Q, PACK, central_draws(Q), 0.02).inflation
        assert list(moved) == pytest.approx([x + 0.02 for x in base])

    def test_moving_the_rates_with_inflation_reacts_far_less_than_leaving_them(self):
        npv = {round(r["shift"], 2): r for r in S["inflation"]}
        stated = npv[0.04]["npv_rates_as_stated"] - npv[-0.04]["npv_rates_as_stated"]
        adjusted = npv[0.04]["npv_rates_adjusted"] - npv[-0.04]["npv_rates_adjusted"]
        assert abs(adjusted) < abs(stated) / 3

    def test_a_shift_that_takes_inflation_to_minus_one_is_refused(self):
        from src.core.canvas.questionnaire import resolve_assumptions

        with pytest.raises(ValueError):
            resolve_assumptions(Q, PACK, -2.0)

    def test_a_row_whose_adjusted_rates_leave_the_valid_range_keeps_the_stated_value(self):
        q = Q.model_copy(update={"financing": Financing(debt_share=0.3, loan_rate=0.0, required_return=0.3)})
        rows = {round(r["shift"], 2): r for r in evaluate(q, PACK, iterations=0).solidity["inflation"]}
        assert len(rows) == 5
        assert rows[-0.04]["npv_rates_adjusted"] is None
        assert rows[-0.04]["npv_rates_as_stated"] is not None
        assert rows[0.04]["npv_rates_adjusted"] is not None

    def test_the_average_inflation_shown_is_the_geometric_mean_of_the_shifted_path(self):
        import math

        base = plan_inputs(Q, PACK, central_draws(Q)).inflation
        for row in S["inflation"]:
            moved = [x + row["shift"] for x in base]
            expected = math.prod(1.0 + x for x in moved) ** (1.0 / len(moved)) - 1.0
            assert row["average_inflation"] == pytest.approx(expected)

    def test_the_payload_carries_every_view(self):
        body = evaluate(Q, PACK, iterations=0).to_dict()["solidity"]
        assert set(body) == {"loan", "costs", "value", "ratios", "inflation"}
