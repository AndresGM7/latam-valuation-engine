"""Loan table, income statement, working capital and free cash flow, on numbers small enough to check by hand.

The figures below are synthetic. The workbook run is tested in
tests/integration/test_workbook_golden.py.
"""

from __future__ import annotations

import pytest

from src.core.financiero import (
    TEXTBOOK,
    WORKBOOK_2016,
    IncomeStatementInputs,
    PlanInputs,
    WorkingCapitalPolicy,
    amortization_schedule,
    financial_plan,
    fixed_payment,
    free_cash_flow,
    income_statement,
    perpetuity_value,
    simple_wacc,
    working_capital,
)


class TestCredit:
    def test_fixed_payment_matches_the_annuity_formula(self):
        # 1,000 at 10% over 2 periods: payment = 1,000 * 0.1 / (1 - 1.1^-2) = 576.190476...
        assert fixed_payment(1_000.0, 0.10, 2) == pytest.approx(576.1904761904761)

    def test_schedule_by_hand(self):
        rows = amortization_schedule(1_000.0, 0.10, 2)
        assert [r.period for r in rows] == [0, 1, 2]
        assert rows[0].balance == 1_000.0 and rows[0].payment == 0.0
        # year 1: interest 100, principal 476.19, balance 523.81
        assert rows[1].interest == pytest.approx(100.0)
        assert rows[1].principal == pytest.approx(476.1904761904761)
        assert rows[1].balance == pytest.approx(523.8095238095239)
        # year 2: interest 52.38, principal 523.81, balance 0
        assert rows[2].interest == pytest.approx(52.38095238095239)
        assert rows[2].balance == pytest.approx(0.0, abs=1e-9)

    def test_principal_repaid_adds_up_to_the_loan(self):
        rows = amortization_schedule(12_345.0, 0.1915, 5)
        assert sum(r.principal for r in rows) == pytest.approx(12_345.0)

    def test_zero_rate_splits_the_principal_evenly(self):
        assert fixed_payment(900.0, 0.0, 3) == pytest.approx(300.0)

    def test_invalid_terms_are_rejected(self):
        with pytest.raises(ValueError, match="periods"):
            fixed_payment(1_000.0, 0.1, 0)
        with pytest.raises(ValueError, match="rate"):
            fixed_payment(1_000.0, -1.0, 3)


def _statement_inputs(**overrides) -> IncomeStatementInputs:
    lines = dict(
        revenue=[1_000.0, 500.0],
        variable_cost=[400.0, 300.0],
        production_salaries=[100.0, 100.0],
        production_depreciation=[10.0, 10.0],
        admin_salaries=[50.0, 50.0],
        admin_depreciation=[10.0, 10.0],
        other_admin_expenses=[5.0, 5.0],
        sales_salaries=[60.0, 60.0],
        distribution_channels=[20.0, 20.0],
        communication_channels=[30.0, 30.0],
        sales_depreciation=[10.0, 10.0],
        other_sales_expenses=[5.0, 5.0],
        interest=[40.0, 20.0],
        tax_rate=[0.30, 0.30],
    )
    lines.update(overrides)
    return IncomeStatementInputs(**lines)


class TestIncomeStatement:
    def test_profitable_year_by_hand(self):
        s = income_statement(_statement_inputs())
        # gross 1,000 - 400 - 100 - 10 = 490; admin 65; sales 125; operating 300
        assert s.gross_profit[0] == pytest.approx(490.0)
        assert s.admin_expenses[0] == pytest.approx(65.0)
        assert s.sales_expenses[0] == pytest.approx(125.0)
        assert s.operating_profit[0] == pytest.approx(300.0)
        # before tax 300 - 40 = 260; taxes 78; net 182
        assert s.profit_before_tax[0] == pytest.approx(260.0)
        assert s.taxes[0] == pytest.approx(78.0)
        assert s.net_income[0] == pytest.approx(182.0)

    def test_loss_year_pays_no_tax(self):
        s = income_statement(_statement_inputs())
        # gross 500 - 300 - 100 - 10 = 90; operating 90 - 65 - 125 = -100; before tax -120
        assert s.operating_profit[1] == pytest.approx(-100.0)
        assert s.profit_before_tax[1] == pytest.approx(-120.0)
        assert s.taxes[1] == 0.0
        assert s.net_income[1] == pytest.approx(-120.0)

    def test_total_depreciation_is_the_sum_of_the_three_lines(self):
        assert _statement_inputs().depreciation == [30.0, 30.0]

    def test_lines_of_different_length_are_rejected(self):
        with pytest.raises(ValueError, match="same years"):
            _statement_inputs(revenue=[1_000.0])

    def test_tax_rate_must_be_a_fraction(self):
        with pytest.raises(ValueError, match="fractions"):
            _statement_inputs(tax_rate=[30.0, 30.0])


POLICY = WorkingCapitalPolicy(
    receivable_days=36, receivable_share=0.5, inventory_days=18, payable_days=72, payable_share=0.5
)


class TestWorkingCapital:
    def test_balances_by_hand(self):
        wc = working_capital([1_000.0, 500.0], [400.0, 300.0], POLICY)
        # receivables 1,000 * 0.5 * 36/360 = 50; inventory 400 * 18/360 = 20; payables 400 * 0.5 * 72/360 = 40
        assert (wc.receivables[0], wc.inventory[0], wc.payables[0]) == pytest.approx((50.0, 20.0, 40.0))
        assert wc.net_working_capital == pytest.approx([30.0, 10.0])

    def test_increments_fund_year_one_up_front_and_recover_at_the_end(self):
        wc = working_capital([1_000.0, 500.0], [400.0, 300.0], POLICY)
        assert wc.increments == pytest.approx([30.0, -20.0, -10.0])
        assert sum(wc.increments) == pytest.approx(0.0)

    def test_invalid_policy_is_rejected(self):
        with pytest.raises(ValueError, match="shares"):
            WorkingCapitalPolicy(30, 1.5, 10, 30, 0.5)
        with pytest.raises(ValueError, match="days"):
            WorkingCapitalPolicy(-1, 0.5, 10, 30, 0.5)


class TestFreeCashFlowConventions:
    def _pieces(self):
        inputs = _statement_inputs()
        return inputs, income_statement(inputs), working_capital(inputs.revenue, inputs.variable_cost, POLICY)

    def test_textbook_flow_by_hand(self):
        inputs, statement, wc = self._pieces()
        f = free_cash_flow(inputs, statement, wc, initial_capex=200.0)
        # year 0: nothing operates; working capital 30 funded; capex 200
        assert f.free_cash_flow[0] == pytest.approx(-230.0)
        # year 1: EBITDA 300 + 30 = 330; operating taxes 300 * 0.3 = 90; increment -20 -> 330 - 90 + 20 = 260
        assert f.ebitda[1] == pytest.approx(330.0)
        assert f.taxes[1] == pytest.approx(90.0)
        assert f.free_cash_flow[1] == pytest.approx(260.0)
        # year 2: EBITDA -100 + 30 = -70; no tax on a loss; recovery of 10 -> -70 + 10 = -60
        assert f.free_cash_flow[2] == pytest.approx(-60.0)

    def test_textbook_flow_does_not_depend_on_interest(self):
        inputs, statement, wc = self._pieces()
        other = _statement_inputs(interest=[0.0, 0.0])
        a = free_cash_flow(inputs, statement, wc, 200.0).free_cash_flow
        b = free_cash_flow(other, income_statement(other), wc, 200.0).free_cash_flow
        assert a == pytest.approx(b)

    def test_workbook_convention_differs_in_its_three_documented_ways(self):
        inputs, statement, wc = self._pieces()
        principal = [100.0, 110.0]
        f = free_cash_flow(inputs, statement, wc, 200.0, convention=WORKBOOK_2016, loan_principal=principal)
        # 1. EBITDA adds the loan principal: 330 + 100
        assert f.ebitda[1] == pytest.approx(430.0)
        # 2. taxes are those of the statement, after interest: (300 - 40) * 0.3 = 78
        assert f.taxes[1] == pytest.approx(78.0)
        # 3. no working-capital recovery in the last year
        assert f.working_capital_increment[2] == 0.0

    def test_workbook_convention_needs_the_loan_principal(self):
        inputs, statement, wc = self._pieces()
        with pytest.raises(ValueError, match="loan principal"):
            free_cash_flow(inputs, statement, wc, 200.0, convention=WORKBOOK_2016)


class TestValuationHelpers:
    def test_perpetuity_by_hand(self):
        # 100 growing 2% discounted at 12%: 102 / 0.10
        assert perpetuity_value(100.0, 0.02, 0.12) == pytest.approx(1_020.0)

    def test_perpetuity_needs_rate_above_growth(self):
        with pytest.raises(ValueError, match="must exceed"):
            perpetuity_value(100.0, 0.05, 0.05)

    def test_simple_wacc_by_hand(self):
        # 0.8 * 0.1915 * 0.7 + 0.2 * 0.3
        assert simple_wacc(0.8, 0.1915, 0.3, 0.3) == pytest.approx(0.16724)


class TestFinancialPlan:
    def _plan(self) -> PlanInputs:
        lines = {
            name: getattr(_statement_inputs(), name)
            for name in (
                "revenue", "variable_cost", "production_salaries", "production_depreciation",
                "admin_salaries", "admin_depreciation", "other_admin_expenses", "sales_salaries",
                "distribution_channels", "communication_channels", "sales_depreciation",
                "other_sales_expenses", "tax_rate",
            )
        }
        return PlanInputs(
            **lines, working_capital_policy=POLICY, initial_capex=200.0, debt_share=0.5,
            loan_rate=0.10, cost_of_equity=0.20, terminal_growth=0.02,
        )

    def test_loan_finances_its_share_of_the_year_zero_outlay(self):
        plan = financial_plan(self._plan())
        # outlay = capex 200 + working capital 30; half of it is debt
        assert plan.debt == pytest.approx(115.0)
        assert plan.equity == pytest.approx(115.0)
        assert plan.schedule[-1].balance == pytest.approx(0.0, abs=1e-9)

    def test_investor_flow_is_project_flow_net_of_debt_service_plus_tax_shield(self):
        plan = financial_plan(self._plan())
        interest, principal = plan.schedule[1].interest, plan.schedule[1].principal
        expected = plan.cash_flow.free_cash_flow[1] - interest + interest * 0.30 - principal
        assert plan.investor_cash_flow[0] == pytest.approx(plan.cash_flow.free_cash_flow[0] + plan.debt)
        assert plan.investor_cash_flow[1] == pytest.approx(expected)

    def test_perpetuity_is_added_to_the_last_year_only(self):
        plan = financial_plan(self._plan())
        fcl = plan.cash_flow.free_cash_flow
        assert plan.project_flows_with_perpetuity[:-1] == pytest.approx(fcl[:-1])
        # the valuation series assumes continuity: instead of recovering the working capital of
        # the last year (10), it funds its growth for the next one (2% of 10)
        recovery = -plan.cash_flow.working_capital_increment[-1]
        assert recovery == pytest.approx(10.0)
        going_concern = fcl[-1] - recovery - 0.02 * 10.0
        assert plan.project_flows_with_perpetuity[-1] == pytest.approx(going_concern + plan.perpetuity)
        assert plan.perpetuity == pytest.approx(going_concern * 1.02 / (plan.wacc - 0.02))

    def test_default_convention_is_the_textbook_one(self):
        plan = self._plan()
        assert financial_plan(plan).cash_flow == financial_plan(plan, TEXTBOOK).cash_flow
        assert financial_plan(plan).cash_flow != financial_plan(plan, WORKBOOK_2016).cash_flow


class TestReviewRegressions:
    def test_payment_is_stable_for_rates_near_zero(self):
        """At a rate of 1e-12 the payment is essentially principal / periods."""
        assert fixed_payment(100.0, 1e-12, 12) == pytest.approx(100.0 / 12, rel=1e-9)
        assert fixed_payment(100.0, 1e-16, 12) == pytest.approx(100.0 / 12, rel=1e-9)

    def _zero_profit_plan(self, years: int, growth: float = 0.0, debt_share: float = 1.0) -> PlanInputs:
        zeros = [0.0] * years
        return PlanInputs(
            revenue=[100.0] * years, variable_cost=[100.0] * years,
            production_salaries=zeros, production_depreciation=zeros, admin_salaries=zeros,
            admin_depreciation=zeros, other_admin_expenses=zeros, sales_salaries=zeros,
            distribution_channels=zeros, communication_channels=zeros, sales_depreciation=zeros,
            other_sales_expenses=zeros, tax_rate=[0.30] * years,
            working_capital_policy=WorkingCapitalPolicy(0, 0.0, 36, 0, 0.0),
            initial_capex=90.0, debt_share=debt_share, loan_rate=0.10, cost_of_equity=0.20,
            terminal_growth=growth,
        )

    def test_no_tax_saving_from_interest_in_a_loss_year(self):
        """Zero operating profit: no tax is paid with or without debt, so interest saves no tax.

        Outlay = capex 90 + inventory 10 = 100, all debt at 10% for one year:
        the investor pays 10 of interest and 100 of principal and saves nothing.
        """
        plan = financial_plan(self._zero_profit_plan(1))
        assert plan.debt == pytest.approx(100.0)
        assert plan.statement.taxes == [0.0]
        project_year_1 = plan.cash_flow.free_cash_flow[1]
        assert plan.investor_cash_flow[1] == pytest.approx(project_year_1 - 10.0 - 100.0)

    def test_workbook_convention_keeps_interest_times_rate(self):
        plan = financial_plan(self._zero_profit_plan(1), WORKBOOK_2016)
        project_year_1 = plan.cash_flow.free_cash_flow[1]
        assert plan.investor_cash_flow[1] == pytest.approx(project_year_1 - 10.0 + 3.0 - 100.0)

    def test_working_capital_recovery_is_not_capitalised_in_the_perpetuity(self):
        """A business that earns nothing is worth nothing as a going concern.

        The explicit flow line recovers the 10 of inventory in year 1 (a project
        that ends); the valuation series, which assumes continuity, does not.
        """
        plan = financial_plan(self._zero_profit_plan(1))
        assert plan.cash_flow.free_cash_flow == pytest.approx([-100.0, 10.0])
        assert plan.perpetuity == pytest.approx(0.0)
        assert plan.project_flows_with_perpetuity == pytest.approx([-100.0, 0.0])

    def test_going_concern_funds_the_working_capital_that_growth_requires(self):
        """Zero profit, inventory of 10, growth 2%, all equity at 20%.

        Year 0: -100 (capex 90 + inventory 10). Year 1 as a going concern: no
        recovery, and 0.2 more inventory for year 2. Perpetuity on -0.2:
        -0.2 * 1.02 / (0.20 - 0.02).
        """
        plan = financial_plan(self._zero_profit_plan(1, growth=0.02, debt_share=0.0))
        assert plan.wacc == pytest.approx(0.20)
        assert plan.perpetuity == pytest.approx(-0.2 * 1.02 / 0.18)
        assert plan.project_flows_with_perpetuity == pytest.approx([-100.0, -0.2 - 0.2 * 1.02 / 0.18])
        assert plan.net_present_value == pytest.approx(-100.0 + (-0.2 - 0.2 * 1.02 / 0.18) / 1.2)

    def test_tax_saving_is_partial_when_interest_exceeds_operating_profit(self):
        """Operating profit 5, interest 10, tax 30%: without debt 1.5 of tax is due, with debt none.

        The saving is 1.5, not interest x rate = 3.
        """
        years = 1
        zeros = [0.0] * years
        plan = PlanInputs(
            revenue=[105.0], variable_cost=[100.0], production_salaries=zeros, production_depreciation=zeros,
            admin_salaries=zeros, admin_depreciation=zeros, other_admin_expenses=zeros, sales_salaries=zeros,
            distribution_channels=zeros, communication_channels=zeros, sales_depreciation=zeros,
            other_sales_expenses=zeros, tax_rate=[0.30],
            working_capital_policy=WorkingCapitalPolicy(0, 0.0, 0, 0, 0.0),
            initial_capex=100.0, debt_share=1.0, loan_rate=0.10, cost_of_equity=0.20, terminal_growth=0.0,
        )
        result = financial_plan(plan)
        assert result.statement.operating_profit == pytest.approx([5.0])
        assert result.statement.taxes == [0.0]
        project = result.cash_flow.free_cash_flow[1]
        assert project == pytest.approx(5.0 - 1.5)
        assert result.investor_cash_flow[1] == pytest.approx(project - 10.0 + 1.5 - 100.0)


class TestCapitalExpenditureAfterYearZero:
    """Replacing assets inside the horizon, and the reinvestment a perpetuity needs."""

    def _plan(self, **changes) -> PlanInputs:
        from dataclasses import replace

        return replace(TestFinancialPlan()._plan(), **changes)

    def test_later_capex_reduces_the_flow_of_its_own_year_only(self):
        base = financial_plan(self._plan())
        n = len(base.cash_flow.free_cash_flow) - 1
        later = [0.0] * n
        later[1] = 40.0
        plan = financial_plan(self._plan(capex=later))
        difference = [b - a for a, b in zip(plan.cash_flow.free_cash_flow, base.cash_flow.free_cash_flow, strict=True)]
        assert difference == pytest.approx([0.0, 0.0, 40.0] + [0.0] * (n - 2))
        assert plan.cash_flow.capital_expenditure == pytest.approx([200.0, 0.0, 40.0] + [0.0] * (n - 2))

    def test_later_capex_is_not_borrowed(self):
        n = len(TestFinancialPlan()._plan().revenue)
        assert financial_plan(self._plan(capex=[25.0] * n)).debt == financial_plan(self._plan()).debt

    def test_capex_with_the_wrong_number_of_years_is_rejected(self):
        with pytest.raises(ValueError, match="one value per projected year"):
            financial_plan(self._plan(capex=[1.0]))

    def test_terminal_capex_lowers_the_perpetuity_by_its_capitalised_amount(self):
        base = financial_plan(self._plan())
        plan = financial_plan(self._plan(terminal_capex=12.0))
        growth, wacc = 0.02, base.wacc
        assert plan.wacc == wacc
        capitalised = 12.0 * (1 + growth) / (wacc - growth)
        assert base.perpetuity - plan.perpetuity == pytest.approx(capitalised)
        # year n itself spends nothing here, so only the perpetuity changes
        assert base.project_flows_with_perpetuity[-1] - plan.project_flows_with_perpetuity[-1] == pytest.approx(capitalised)
        assert plan.cash_flow.free_cash_flow == base.cash_flow.free_cash_flow

    def test_a_lumpy_last_year_is_paid_once_and_does_not_enter_the_perpetuity(self):
        n = len(TestFinancialPlan()._plan().revenue)
        lumpy = [0.0] * (n - 1) + [90.0]
        smooth = financial_plan(self._plan(terminal_capex=12.0))
        plan = financial_plan(self._plan(capex=lumpy, terminal_capex=12.0))
        assert plan.perpetuity == pytest.approx(smooth.perpetuity)
        assert plan.project_flows_with_perpetuity[-1] == pytest.approx(smooth.project_flows_with_perpetuity[-1] - 90.0)

    def test_without_terminal_capex_the_perpetuity_grows_from_the_flow_of_year_n_as_spent(self):
        n = len(TestFinancialPlan()._plan().revenue)
        base = financial_plan(self._plan())
        plan = financial_plan(self._plan(capex=[0.0] * (n - 1) + [90.0]))
        growth, wacc = 0.02, base.wacc
        assert base.perpetuity - plan.perpetuity == pytest.approx(90.0 * (1 + growth) / (wacc - growth))

    def test_no_loan_when_the_year_zero_outlay_is_not_positive(self):
        """No assets and suppliers financing more than customers owe: there is nothing to borrow for."""
        policy = WorkingCapitalPolicy(
            receivable_days=0, receivable_share=0.0, inventory_days=0, payable_days=60, payable_share=1.0
        )
        plan = financial_plan(self._plan(initial_capex=0.0, working_capital_policy=policy))
        assert plan.working_capital.increments[0] < 0
        assert plan.debt == 0.0
        assert all(row.interest == 0.0 for row in plan.schedule)
        # with no loan the cost of capital is the owners' required return, whatever debt share was asked
        assert plan.wacc == pytest.approx(0.20)

