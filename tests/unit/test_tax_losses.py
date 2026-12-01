"""Carrying tax losses forward: worked by hand on small sequences."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.core.financiero import (
    LossCarryforward,
    PlanInputs,
    WorkingCapitalPolicy,
    financial_plan,
    taxable_profit_after_losses,
)

UNLIMITED = LossCarryforward()


class TestTaxableProfit:
    def test_a_loss_is_deducted_from_the_next_profits_until_used(self):
        assert taxable_profit_after_losses([-100, 60, 60, 60], UNLIMITED) == [0, 0, 20, 60]

    def test_without_losses_the_profit_is_taxed_in_full(self):
        assert taxable_profit_after_losses([10, 20], UNLIMITED) == [10, 20]

    def test_a_loss_expires_after_the_stated_number_of_years(self):
        # usable in years 1 and 2 after the loss only: 30 + 30 used, 40 expires
        assert taxable_profit_after_losses([-100, 30, 30, 30], LossCarryforward(years=2)) == [0, 0, 0, 30]

    def test_older_losses_are_used_first(self):
        # losses of 50 (year 0) and 50 (year 1), 2-year limit. Year 2 uses 40 of the year-0 loss; its last 10
        # expire before year 3, which can only use the 50 of year 1: 100 - 50 = 50 is taxed.
        rule = LossCarryforward(years=2)
        assert taxable_profit_after_losses([-50, -50, 40, 100], rule) == [0, 0, 0, 50]

    def test_a_cap_limits_the_offset_to_a_share_of_the_year_profit(self):
        # Brazil-style 30% cap: of a 100 profit only 30 can be offset each year
        rule = LossCarryforward(cap_share=0.30)
        assert taxable_profit_after_losses([-50, 100, 100], rule) == pytest.approx([0, 70, 80])

    def test_an_indexed_loss_grows_with_inflation_before_it_is_used(self):
        rule = LossCarryforward(indexed=True)
        # the loss of 100 is worth 110 in year 1 and 121 in year 2
        assert taxable_profit_after_losses([-100, 50, 100], rule, [0.0, 0.10, 0.10]) == pytest.approx([0, 0, 100 - 66])

    def test_an_indexed_rule_needs_inflation(self):
        with pytest.raises(ValueError, match="one inflation rate per year"):
            taxable_profit_after_losses([-1, 1], LossCarryforward(indexed=True))

    @pytest.mark.parametrize(("changes", "message"), [({"years": 0}, "at least one"), ({"cap_share": 0.0}, "cap_share")])
    def test_invalid_rules_are_rejected(self, changes, message):
        with pytest.raises(ValueError, match=message):
            LossCarryforward(**changes)


def plan(revenue, **changes) -> PlanInputs:
    zero = [0.0] * len(revenue)
    fields = dict(
        revenue=revenue, variable_cost=zero, production_salaries=[100.0] * len(revenue),
        production_depreciation=zero, admin_salaries=zero, admin_depreciation=zero, other_admin_expenses=zero,
        sales_salaries=zero, distribution_channels=zero, communication_channels=zero, sales_depreciation=zero,
        other_sales_expenses=zero, tax_rate=[0.30] * len(revenue),
        working_capital_policy=WorkingCapitalPolicy(
            receivable_days=0, receivable_share=0.0, inventory_days=0, payable_days=0, payable_share=0.0
        ),
        initial_capex=0.0, debt_share=0.0, loan_rate=0.0, cost_of_equity=0.20, terminal_growth=0.0,
    )
    fields.update(changes)
    return PlanInputs(**fields)


class TestInTheChain:
    def test_without_a_rule_the_chain_is_unchanged(self):
        assert financial_plan(plan([50.0, 300.0])).statement.taxes == pytest.approx([0.0, 60.0])

    def test_the_loss_of_year_1_lowers_the_taxes_of_year_2(self):
        # operating profit -50 then 200: taxable 150 in year 2
        result = financial_plan(plan([50.0, 300.0], loss_carryforward=UNLIMITED))
        assert result.statement.taxes == pytest.approx([0.0, 45.0])
        assert result.cash_flow.taxes == pytest.approx([0.0, 0.0, 45.0])

    def test_with_a_loan_the_tax_saving_from_interest_shows_up_when_the_loss_is_absorbed(self):
        """Interest of 10 deepens the year-1 loss; the tax it saves is paid less in year 2."""
        base = plan([50.0, 300.0], initial_capex=100.0, debt_share=0.5, loan_rate=0.10, loss_carryforward=UNLIMITED)
        result = financial_plan(base)
        interest = [row.interest for row in result.schedule[1:]]
        operating = result.statement.operating_profit
        # statement: losses after interest carried forward
        before_tax = [o - i for o, i in zip(operating, interest, strict=True)]
        assert result.statement.taxes == pytest.approx([0.0, (before_tax[1] + before_tax[0]) * 0.30])
        saving = [o - s for o, s in zip(result.cash_flow.taxes[1:], result.statement.taxes, strict=True)]
        assert saving[0] == 0.0 and saving[1] == pytest.approx((interest[0] + interest[1]) * 0.30)

    def test_indexed_rule_uses_the_inflation_of_the_plan(self):
        indexed = LossCarryforward(indexed=True)
        result = financial_plan(plan([50.0, 300.0], loss_carryforward=indexed, inflation=[0.0, 0.20]))
        assert result.statement.taxes == pytest.approx([0.0, (200.0 - 60.0) * 0.30])

    def test_the_perpetuity_pays_the_full_tax_rate_after_the_losses_of_year_n(self):
        """Operating profit -100, 40, 60 and 60 for ever; no growth; 30% tax; owners require 20%.

        Year 3 still offsets 60 of the year-1 loss and pays no tax, but every later year pays 18:
        the perpetuity is (60 - 18) / 0.20 = 210, not 60 / 0.20 = 300.
        """
        revenue = [0.0, 140.0, 160.0]
        result = financial_plan(plan(revenue, loss_carryforward=LossCarryforward(years=4)))
        assert result.statement.operating_profit == pytest.approx([-100.0, 40.0, 60.0])
        assert result.cash_flow.taxes == pytest.approx([0.0, 0.0, 0.0, 0.0])
        assert result.perpetuity == pytest.approx(210.0)
        assert result.project_flows_with_perpetuity[-1] == pytest.approx(60.0 + 210.0)

    def test_without_losses_in_year_n_the_perpetuity_is_unchanged(self):
        with_rule = financial_plan(plan([300.0, 300.0], loss_carryforward=UNLIMITED))
        without = financial_plan(plan([300.0, 300.0]))
        assert with_rule.perpetuity == pytest.approx(without.perpetuity)

    def test_the_rule_raises_value_when_early_years_lose_money(self):
        without = financial_plan(plan([50.0, 300.0, 300.0]))
        with_rule = financial_plan(replace(plan([50.0, 300.0, 300.0]), loss_carryforward=UNLIMITED))
        assert with_rule.net_present_value > without.net_present_value
