"""Net operating working capital (capital de trabajo neto operativo, "KTNO").

Port of the workbook sheet `KTNO`. Turnover is expressed in days of a 360-day
year, and only a share of sales is on credit and only a share of purchases is
paid later:

    receivables_t = revenue_t * receivable_share * receivable_days / 360
    inventory_t   = variable_cost_t * inventory_days / 360
    payables_t    = variable_cost_t * payable_share * payable_days / 360
    KTNO_t        = receivables_t + inventory_t - payables_t

Increments (investment in working capital; a negative increment releases cash):

    year 0          : KTNO_1            (the working capital year 1 needs is funded up front)
    year t, 1..n-1  : KTNO_{t+1} - KTNO_t
    year n          : -KTNO_n           (recovery at the end of the horizon)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class WorkingCapitalPolicy:
    receivable_days: float
    receivable_share: float
    inventory_days: float
    payable_days: float
    payable_share: float
    days_in_year: int = 360

    def __post_init__(self) -> None:
        if min(self.receivable_days, self.inventory_days, self.payable_days) < 0:
            raise ValueError("days cannot be negative")
        if not (0.0 <= self.receivable_share <= 1.0 and 0.0 <= self.payable_share <= 1.0):
            raise ValueError("shares must be fractions in [0, 1]")
        if self.days_in_year <= 0:
            raise ValueError("days_in_year must be positive")


@dataclass(frozen=True)
class WorkingCapital:
    """Balances for years 1..n and increments for years 0..n."""

    receivables: list[float]
    inventory: list[float]
    payables: list[float]
    net_working_capital: list[float]
    increments: list[float]


def working_capital(
    revenue: Sequence[float],
    variable_cost: Sequence[float],
    policy: WorkingCapitalPolicy,
) -> WorkingCapital:
    if len(revenue) != len(variable_cost) or not revenue:
        raise ValueError("revenue and variable_cost must cover the same years (at least one)")
    days = policy.days_in_year
    receivables = [r * policy.receivable_share * policy.receivable_days / days for r in revenue]
    inventory = [c * policy.inventory_days / days for c in variable_cost]
    payables = [c * policy.payable_share * policy.payable_days / days for c in variable_cost]
    net = [r + i - p for r, i, p in zip(receivables, inventory, payables, strict=True)]
    increments = [net[0]] + [net[t] - net[t - 1] for t in range(1, len(net))] + [-net[-1]]
    return WorkingCapital(
        receivables=receivables,
        inventory=inventory,
        payables=payables,
        net_working_capital=net,
        increments=increments,
    )


__all__ = ["WorkingCapitalPolicy", "WorkingCapital", "working_capital"]
