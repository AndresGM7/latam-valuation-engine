"""Income statement (estado de resultados, "PyG"). Port of the workbook sheet `PyG`.

Every input is a sequence with one value per projected year, in the same
currency unit. The statement is:

    gross profit      = revenue - variable cost - production salaries - production depreciation
    admin expenses    = admin salaries + admin depreciation + other admin expenses
    sales expenses    = sales salaries + distribution channels + communication channels
                        + sales depreciation + other sales expenses
    operating profit  = gross profit - admin expenses - sales expenses
    profit before tax = operating profit - interest
    taxes             = profit before tax * tax rate, or 0 when the profit is not positive
    net income        = profit before tax - taxes

As in the workbook, by default a loss creates no tax credit and is not carried
forward. With a `LossCarryforward` rule, the taxes of a profitable year are
computed on the profit left after deducting earlier losses
(`tax_losses.taxable_profit_after_losses`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, fields

from .tax_losses import LossCarryforward, taxable_profit_after_losses


@dataclass(frozen=True)
class IncomeStatementInputs:
    """Yearly lines of the statement. All sequences must have the same length."""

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
    interest: Sequence[float]
    tax_rate: Sequence[float]

    def __post_init__(self) -> None:
        lengths = {f.name: len(getattr(self, f.name)) for f in fields(self)}
        if len(set(lengths.values())) != 1:
            raise ValueError(f"all lines must cover the same years: {lengths}")
        if not self.revenue:
            raise ValueError("at least one year is required")
        if any(not 0.0 <= rate < 1.0 for rate in self.tax_rate):
            raise ValueError("tax rates must be fractions in [0, 1)")

    @property
    def years(self) -> int:
        return len(self.revenue)

    @property
    def depreciation(self) -> list[float]:
        """Total depreciation charged in the statement, per year."""
        return [
            p + a + s
            for p, a, s in zip(
                self.production_depreciation, self.admin_depreciation, self.sales_depreciation, strict=True
            )
        ]


@dataclass(frozen=True)
class IncomeStatement:
    """Computed lines, one value per year."""

    gross_profit: list[float]
    admin_expenses: list[float]
    sales_expenses: list[float]
    operating_profit: list[float]
    interest: list[float]
    profit_before_tax: list[float]
    taxes: list[float]
    net_income: list[float]


def income_statement(
    inputs: IncomeStatementInputs,
    carryforward: LossCarryforward | None = None,
    inflation: Sequence[float] | None = None,
) -> IncomeStatement:
    gross, admin, sales, operating, before_tax, taxes, net = [], [], [], [], [], [], []
    for t in range(inputs.years):
        g = (
            inputs.revenue[t]
            - inputs.variable_cost[t]
            - inputs.production_salaries[t]
            - inputs.production_depreciation[t]
        )
        a = inputs.admin_salaries[t] + inputs.admin_depreciation[t] + inputs.other_admin_expenses[t]
        s = (
            inputs.sales_salaries[t]
            + inputs.distribution_channels[t]
            + inputs.communication_channels[t]
            + inputs.sales_depreciation[t]
            + inputs.other_sales_expenses[t]
        )
        op = g - a - s
        pbt = op - inputs.interest[t]
        gross.append(g)
        admin.append(a)
        sales.append(s)
        operating.append(op)
        before_tax.append(pbt)
    if carryforward is None:
        taxable = [max(pbt, 0.0) for pbt in before_tax]
    else:
        taxable = taxable_profit_after_losses(before_tax, carryforward, inflation)
    for pbt, base, rate in zip(before_tax, taxable, inputs.tax_rate, strict=True):
        tax = base * rate
        taxes.append(tax)
        net.append(pbt - tax)
    return IncomeStatement(
        gross_profit=gross,
        admin_expenses=admin,
        sales_expenses=sales,
        operating_profit=operating,
        interest=list(inputs.interest),
        profit_before_tax=before_tax,
        taxes=taxes,
        net_income=net,
    )


__all__ = ["IncomeStatementInputs", "IncomeStatement", "income_statement"]
