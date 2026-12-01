"""Financial chain ported from the workshop workbook.

    loan table -> income statement (PyG) -> working capital (KTNO) -> free cash flow (FCL)

`financial_plan` runs the whole chain. See `free_cash_flow.py` for the two
conventions (`TEXTBOOK` and `WORKBOOK_2016`).
"""

from .credit import CreditRow, amortization_schedule, fixed_payment
from .free_cash_flow import (
    TEXTBOOK,
    WORKBOOK_2016,
    CashFlowConvention,
    FinancialPlan,
    FreeCashFlow,
    PlanInputs,
    financial_plan,
    free_cash_flow,
    perpetuity_value,
    simple_wacc,
)
from .income_statement import IncomeStatement, IncomeStatementInputs, income_statement
from .tax_losses import LossCarryforward, taxable_profit_after_losses
from .working_capital import WorkingCapital, WorkingCapitalPolicy, working_capital

__all__ = [
    "CreditRow", "amortization_schedule", "fixed_payment",
    "IncomeStatement", "IncomeStatementInputs", "income_statement",
    "WorkingCapital", "WorkingCapitalPolicy", "working_capital",
    "CashFlowConvention", "TEXTBOOK", "WORKBOOK_2016",
    "FreeCashFlow", "free_cash_flow", "perpetuity_value", "simple_wacc",
    "PlanInputs", "FinancialPlan", "financial_plan",
    "LossCarryforward", "taxable_profit_after_losses",
]
