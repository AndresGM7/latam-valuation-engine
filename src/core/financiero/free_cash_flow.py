"""Free cash flow (flujo de caja libre, "FCL") and the plan that chains the whole workbook.

Port of the workbook sheet `FCL`. Years run from 0 (the investment) to n.

    EBITDA_t              = operating profit_t + depreciation_t
    gross cash flow_t     = EBITDA_t - taxes_t
    operating cash flow_t = gross cash flow_t - working capital increment_t
    FCL_0                 = operating cash flow_0 - initial capital expenditure
    FCL_t                 = operating cash flow_t - capital expenditure_t   (t >= 1)

The workbook invests once, in year 0. `PlanInputs.capex` adds the capital
expenditure of later years (replacing assets whose life ends inside the
horizon); it defaults to none, which is the workbook's case.

Two conventions are available:

`TEXTBOOK` (default)
    Taxes are the operating taxes (operating profit x tax rate, zero on a loss),
    so the flow does not depend on financing. Working capital is recovered in
    the last year. With `PlanInputs.loss_carryforward`, the operating losses of
    early years reduce the operating taxes of later years, and the statement
    does the same with its own losses after interest.

`WORKBOOK_2016`
    Reproduces the original workbook exactly. It differs from the textbook in
    three ways, each of which is a documented departure rather than a
    recommendation:
    1. EBITDA also adds the loan principal repaid in the year (the sheet adds
       `Credito!Amortizaciones`, a financing flow, as if it were amortisation
       of assets).
    2. Taxes are those of the income statement, after interest. The investor
       cash flow then adds the interest tax shield again.
    3. The working capital recovery of the last year is multiplied by zero.

Valuation: a perpetuity is added to the last year and the series is discounted
at  WACC = wd * kd * (1 - t) + we * ke. A perpetuity means the business
continues. Under `TEXTBOOK` the valuation series therefore replaces the
last-year recovery of working capital with the funding that growth requires,
`terminal growth x KTNO_n`, and the perpetuity is computed on that flow. (The
`free_cash_flow` line itself keeps the recovery: it describes a project that
ends.) Under `WORKBOOK_2016` the series is the workbook's, unchanged.

A perpetuity also needs the assets to be kept up. With no capital expenditure
after year 0 the terminal flow keeps the depreciation tax saving of assets that
are never replaced, and the value is overstated. `PlanInputs.terminal_capex`
states the yearly reinvestment assumed from year n + 1 on, in year-n money. The
perpetuity then grows from the flow of year n with that reinvestment in place
of what year n actually spends, which can be lumpy; year n itself keeps what it
spends. Likewise, when losses brought forward lower the taxes of year n, the
perpetuity grows from that flow with the taxes at the full rate: the saving
belongs to year n, and losses still unused after it are ignored.

Investor cash flow: project flow - interest - principal + tax saving from
interest. Under `TEXTBOOK` the saving is the tax actually avoided: operating
taxes minus the taxes of the statement. Without loss carry-forward it is zero
when the operating profit is not positive, and smaller than interest x rate
when interest exceeds the operating profit; with carry-forward, interest that
deepens a loss saves tax in the later year that absorbs it. Under `WORKBOOK_2016` it is interest x tax rate, as in the
workbook.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ..valuation.irr import IRRResult, internal_rate_of_return, net_present_value
from .credit import CreditRow, amortization_schedule
from .income_statement import IncomeStatement, IncomeStatementInputs, income_statement
from .tax_losses import LossCarryforward, taxable_profit_after_losses
from .working_capital import WorkingCapital, WorkingCapitalPolicy, working_capital


@dataclass(frozen=True)
class CashFlowConvention:
    taxes: Literal["operating", "after_interest"]
    loan_principal_in_ebitda: bool
    recover_working_capital_at_end: bool


TEXTBOOK = CashFlowConvention(taxes="operating", loan_principal_in_ebitda=False, recover_working_capital_at_end=True)
WORKBOOK_2016 = CashFlowConvention(
    taxes="after_interest", loan_principal_in_ebitda=True, recover_working_capital_at_end=False
)


@dataclass(frozen=True)
class FreeCashFlow:
    """Lines for years 0..n."""

    ebitda: list[float]
    taxes: list[float]
    gross_cash_flow: list[float]
    working_capital_increment: list[float]
    operating_cash_flow: list[float]
    capital_expenditure: list[float]
    free_cash_flow: list[float]


def free_cash_flow(
    inputs: IncomeStatementInputs,
    statement: IncomeStatement,
    wc: WorkingCapital,
    initial_capex: float,
    *,
    convention: CashFlowConvention = TEXTBOOK,
    loan_principal: Sequence[float] | None = None,
    later_capex: Sequence[float] | None = None,
    carryforward: LossCarryforward | None = None,
    inflation: Sequence[float] | None = None,
) -> FreeCashFlow:
    n = inputs.years
    if later_capex is not None and len(later_capex) != n:
        raise ValueError("capital expenditure after year 0 must have one value per projected year")
    if len(wc.increments) != n + 1:
        raise ValueError("working capital must cover the same years as the statement")
    if convention.loan_principal_in_ebitda and (loan_principal is None or len(loan_principal) != n):
        raise ValueError("this convention needs the loan principal repaid in each year")

    depreciation = inputs.depreciation
    if carryforward is None:
        operating_base = [max(op, 0.0) for op in statement.operating_profit]
    else:
        # The unlevered firm carries forward its own operating losses.
        operating_base = taxable_profit_after_losses(statement.operating_profit, carryforward, inflation)
    ebitda, taxes = [0.0], [0.0]
    for t in range(n):
        value = statement.operating_profit[t] + depreciation[t]
        if convention.loan_principal_in_ebitda:
            value += loan_principal[t]  # type: ignore[index]
        ebitda.append(value)
        if convention.taxes == "after_interest":
            taxes.append(statement.taxes[t])
        else:
            taxes.append(operating_base[t] * inputs.tax_rate[t])

    increments = list(wc.increments)
    if not convention.recover_working_capital_at_end:
        increments[-1] = 0.0

    gross = [e - x for e, x in zip(ebitda, taxes, strict=True)]
    operating = [g - i for g, i in zip(gross, increments, strict=True)]
    capex = [initial_capex] + ([0.0] * n if later_capex is None else [float(x) for x in later_capex])
    fcf = [o - c for o, c in zip(operating, capex, strict=True)]
    return FreeCashFlow(
        ebitda=ebitda,
        taxes=taxes,
        gross_cash_flow=gross,
        working_capital_increment=increments,
        operating_cash_flow=operating,
        capital_expenditure=capex,
        free_cash_flow=fcf,
    )


def perpetuity_value(last_flow: float, growth: float, rate: float) -> float:
    """Value at year n of the flows after it:  last_flow * (1 + g) / (rate - g)."""
    if rate <= growth:
        raise ValueError(f"the discount rate ({rate}) must exceed the growth rate ({growth})")
    return last_flow * (1.0 + growth) / (rate - growth)


def simple_wacc(debt_share: float, cost_of_debt: float, tax_rate: float, cost_of_equity: float) -> float:
    """wd * kd * (1 - t) + (1 - wd) * ke, all as fractions."""
    if not 0.0 <= debt_share <= 1.0:
        raise ValueError("debt_share must be a fraction in [0, 1]")
    return debt_share * cost_of_debt * (1.0 - tax_rate) + (1.0 - debt_share) * cost_of_equity


@dataclass(frozen=True)
class PlanInputs:
    """Everything the chain needs. Yearly sequences cover years 1..n; amounts share one currency unit."""

    revenue: Sequence[float]
    variable_cost: Sequence[float]
    production_salaries: Sequence[float]
    production_depreciation: Sequence[float]
    admin_salaries: Sequence[float]
    admin_depreciation: Sequence[float]
    other_admin_expenses: Sequence[float]
    sales_salaries: Sequence[float]
    distribution_channels: Sequence[float]
    communication_channels: Sequence[float]
    sales_depreciation: Sequence[float]
    other_sales_expenses: Sequence[float]
    tax_rate: Sequence[float]
    working_capital_policy: WorkingCapitalPolicy
    initial_capex: float
    debt_share: float
    loan_rate: float
    cost_of_equity: float
    terminal_growth: float
    capex: Sequence[float] | None = None
    terminal_capex: float | None = None
    loss_carryforward: LossCarryforward | None = None
    inflation: Sequence[float] | None = None


@dataclass(frozen=True)
class FinancialPlan:
    debt: float
    equity: float
    schedule: list[CreditRow]
    statement: IncomeStatement
    working_capital: WorkingCapital
    cash_flow: FreeCashFlow
    investor_cash_flow: list[float]
    wacc: float
    perpetuity: float
    project_flows_with_perpetuity: list[float]
    investor_flows_with_perpetuity: list[float]
    net_present_value: float
    project_irr: IRRResult
    investor_irr: IRRResult


def financial_plan(plan: PlanInputs, convention: CashFlowConvention = TEXTBOOK) -> FinancialPlan:
    """Loan table -> income statement -> working capital -> free cash flow -> valuation.

    The loan finances `debt_share` of the year-0 outlay (capital expenditure plus
    the working capital funded up front), repaid over the projected years. The
    year-0 outlay does not depend on the loan, so there is no circularity.
    Capital expenditure of later years is paid out of the cash flow, not borrowed.
    """
    n = len(plan.revenue)
    wc = working_capital(plan.revenue, plan.variable_cost, plan.working_capital_policy)
    outlay = plan.initial_capex + wc.increments[0]
    # With nothing to buy and suppliers financing the first year, the outlay is not positive: no loan.
    debt = plan.debt_share * max(outlay, 0.0)
    equity = outlay - debt
    schedule = amortization_schedule(debt, plan.loan_rate, n)
    interest = [row.interest for row in schedule[1:]]
    principal = [row.principal for row in schedule[1:]]

    inputs = IncomeStatementInputs(
        revenue=plan.revenue,
        variable_cost=plan.variable_cost,
        production_salaries=plan.production_salaries,
        production_depreciation=plan.production_depreciation,
        admin_salaries=plan.admin_salaries,
        admin_depreciation=plan.admin_depreciation,
        other_admin_expenses=plan.other_admin_expenses,
        sales_salaries=plan.sales_salaries,
        distribution_channels=plan.distribution_channels,
        communication_channels=plan.communication_channels,
        sales_depreciation=plan.sales_depreciation,
        other_sales_expenses=plan.other_sales_expenses,
        interest=interest,
        tax_rate=plan.tax_rate,
    )
    statement = income_statement(inputs, plan.loss_carryforward, plan.inflation)
    cash_flow = free_cash_flow(
        inputs, statement, wc, plan.initial_capex, convention=convention, loan_principal=principal,
        later_capex=plan.capex, carryforward=plan.loss_carryforward, inflation=plan.inflation,
    )
    fcl = cash_flow.free_cash_flow

    if convention.taxes == "operating":
        operating_taxes = cash_flow.taxes[1:]
        tax_saving = [o - s for o, s in zip(operating_taxes, statement.taxes, strict=True)]
    else:
        tax_saving = [i * rate for i, rate in zip(interest, plan.tax_rate, strict=True)]
    investor = [fcl[0] + debt] + [
        fcl[t] - interest[t - 1] + tax_saving[t - 1] - principal[t - 1] for t in range(1, n + 1)
    ]

    # The weight of debt is the share actually borrowed: none when there was nothing to finance.
    debt_weight = plan.debt_share if debt > 0 else 0.0
    wacc = simple_wacc(debt_weight, plan.loan_rate, plan.tax_rate[0], plan.cost_of_equity)
    if convention.recover_working_capital_at_end:
        # Going concern: instead of recovering working capital, fund its growth for the next year.
        going_concern_increment = plan.terminal_growth * wc.net_working_capital[-1]
        adjustment = cash_flow.working_capital_increment[-1] - going_concern_increment
    else:
        adjustment = 0.0
    last_project = fcl[-1] + adjustment
    last_investor = investor[-1] + adjustment
    terminal_base = last_project
    if plan.terminal_capex is not None:
        # Steady state: later years reinvest `terminal_capex`, whatever year n happened to spend.
        terminal_base += cash_flow.capital_expenditure[-1] - plan.terminal_capex
    if plan.loss_carryforward is not None and convention.taxes == "operating":
        # Losses brought forward lower the taxes of year n only; the years after pay the full rate.
        full_taxes = max(statement.operating_profit[-1], 0.0) * plan.tax_rate[-1]
        terminal_base -= full_taxes - cash_flow.taxes[-1]
    perpetuity = perpetuity_value(terminal_base, plan.terminal_growth, wacc)
    project_flows = [*fcl[:-1], last_project + perpetuity]
    investor_flows = [*investor[:-1], last_investor + perpetuity]
    return FinancialPlan(
        debt=debt,
        equity=equity,
        schedule=schedule,
        statement=statement,
        working_capital=wc,
        cash_flow=cash_flow,
        investor_cash_flow=investor,
        wacc=wacc,
        perpetuity=perpetuity,
        project_flows_with_perpetuity=project_flows,
        investor_flows_with_perpetuity=investor_flows,
        net_present_value=net_present_value(wacc, project_flows),
        project_irr=internal_rate_of_return(project_flows),
        investor_irr=internal_rate_of_return(investor_flows),
    )


__all__ = [
    "CashFlowConvention",
    "TEXTBOOK",
    "WORKBOOK_2016",
    "FreeCashFlow",
    "free_cash_flow",
    "perpetuity_value",
    "simple_wacc",
    "PlanInputs",
    "FinancialPlan",
    "financial_plan",
]
