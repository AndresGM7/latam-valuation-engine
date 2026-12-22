"""The plan by month: seasonality and prices inside the year, on top of the yearly plan.

The yearly plan is the one that is valued: taxes, working capital, loan and
net present value are yearly. This module spreads each year over its twelve
months and answers what a year cannot: in which month the business needs the
most cash.

How a year is spread:

    revenue_m     = yearly revenue x weight_m
    weight_m      = season_m x price_m / sum over the year of (season x price)
    season_m      = the weight of the calendar month (`Market.seasonality`)
    price_m       = (1 + inflation_t) ^ ((m + 0.5) / 12), m = 0..11 inside year t
    variable and distribution costs follow revenue
    fixed cash costs (salaries, overheads, advertising) = yearly amount x price_m / sum(price)

    operating_cash_m = revenue_m - variable_m - distribution_m - fixed_m
    free_cash_flow_m = yearly free cash flow / 12 + (operating_cash_m - yearly operating cash / 12)

The yearly free cash flow, which holds taxes, working capital and purchases of
assets, is spread evenly; only what seasonality and prices move is placed in its
month. The months of a year add up to the yearly figure, so the cumulative
cash at each year end is the yearly plan's. What the monthly view adds is the
path between year ends, and with it the lowest point of that path.

A year here is a year of operation, as in the yearly plan: its inflation rate is
the one the yearly plan gives that year, even when the year starts in July and
spans two calendar years.

Not modelled: customers ramping up inside the year (a year's customers are
all there from its first month), months of delay between a sale and the cash,
and taxes paid in the month they accrue. These are limits of the monthly
view, not of the yearly plan.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..financiero import FinancialPlan, PlanInputs

MONTHS = 12


@dataclass(frozen=True)
class MonthlyView:
    """Month 0 is the purchase of assets before the first month; months 1..12n follow."""

    calendar_month: list[int]
    revenue: list[float]
    operating_cash_flow: list[float]
    free_cash_flow: list[float]
    cumulative_cash: list[float]
    peak_funding_need: float
    peak_funding_month: int

    def to_dict(self) -> dict:
        return {
            "calendar_month": self.calendar_month,
            "revenue": self.revenue,
            "operating_cash_flow": self.operating_cash_flow,
            "free_cash_flow": self.free_cash_flow,
            "cumulative_cash": self.cumulative_cash,
            "peak_funding_need": self.peak_funding_need,
            "peak_funding_month": self.peak_funding_month,
        }


def season_weights(seasonality: list[float] | None) -> np.ndarray:
    """Twelve weights, January first, scaled to add up to 12 (a flat year is twelve ones)."""
    if seasonality is None:
        return np.ones(MONTHS)
    w = np.asarray(seasonality, dtype=float)
    # Divide by the largest weight first: twelve tiny weights would overflow the scale factor.
    w = w / w.max()
    return w * (MONTHS / w.sum())


def _price_path(inflation: float) -> np.ndarray:
    return (1.0 + inflation) ** ((np.arange(MONTHS) + 0.5) / MONTHS)


def monthly_view(
    plan: PlanInputs,
    result: FinancialPlan,
    seasonality: list[float] | None,
    start_month: int,
) -> MonthlyView:
    n = len(plan.revenue)
    inflation = list(plan.inflation) if plan.inflation is not None else [0.0] * n
    if len(inflation) < n or any(rate <= -1.0 for rate in inflation[:n]):
        raise ValueError("monthly_view needs one inflation rate above -100% for every year of the plan")
    season_by_calendar = season_weights(seasonality)
    flows = result.cash_flow.free_cash_flow

    calendar = [((start_month - 1 + k) % MONTHS) + 1 for k in range(n * MONTHS)]
    revenue: list[float] = [0.0]
    operating: list[float] = [0.0]
    free: list[float] = [float(flows[0])]

    for t in range(n):
        months = slice(t * MONTHS, (t + 1) * MONTHS)
        season = season_by_calendar[np.asarray(calendar[months]) - 1]
        price = _price_path(inflation[t])
        revenue_weight = season * price
        revenue_weight = revenue_weight / revenue_weight.sum()
        price_weight = price / price.sum()

        yearly_revenue = plan.revenue[t]
        variable = plan.variable_cost[t]
        distribution = plan.distribution_channels[t]
        fixed = (
            plan.production_salaries[t]
            + plan.admin_salaries[t]
            + plan.sales_salaries[t]
            + plan.other_admin_expenses[t]
            + plan.communication_channels[t]
            + plan.other_sales_expenses[t]
        )
        month_revenue = yearly_revenue * revenue_weight
        month_operating = (yearly_revenue - variable - distribution) * revenue_weight - fixed * price_weight
        yearly_operating = float(month_operating.sum())
        month_free = flows[t + 1] / MONTHS + (month_operating - yearly_operating / MONTHS)

        revenue.extend(float(x) for x in month_revenue)
        operating.extend(float(x) for x in month_operating)
        free.extend(float(x) for x in month_free)

    cumulative = np.cumsum(free)
    lowest = float(min(cumulative.min(), 0.0))
    return MonthlyView(
        calendar_month=calendar,
        revenue=revenue,
        operating_cash_flow=operating,
        free_cash_flow=free,
        cumulative_cash=[float(x) for x in cumulative],
        peak_funding_need=-lowest,
        peak_funding_month=int(np.argmin(cumulative)) if lowest < 0 else 0,
    )
