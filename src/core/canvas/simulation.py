"""Run a financial plan many times with random inputs and summarise the outcomes.

A sampler turns a random generator into one set of plan inputs; `simulate`
calls it once per iteration and keeps the net present value and the two rates
of return of each plan. The summary reports ranges, not a single number: the
point of the exercise is to see how wide the outcome is and how often it is
negative.

Two questions are answered with a present value, which always exists, rather
than with a rate of return, which may not: "is the project worth more than it
costs at the cost of capital" (net present value of the project flows) and "do
the owners earn more than the return they require" (`owners_net_present_value`
above zero). A rate of
return of the project is kept only when the plan has exactly one between -99%
and 1,000% (see `src/core/valuation/irr.py`); the summary says in what share of
the iterations that happened.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..financiero import (
    TEXTBOOK,
    CashFlowConvention,
    FinancialPlan,
    PlanInputs,
    financial_plan,
    perpetuity_value,
)
from ..valuation.irr import net_present_value

PERCENTILES = (5, 25, 50, 75, 95)


def owners_net_present_value(plan: FinancialPlan, inputs: PlanInputs) -> float:
    """Present value, at the return the owners require, of what the owners put in and take out.

    Years 0 to n are the flows to the owners (project flow, plus the loan,
    minus its service). After year n the loan is repaid, so the owners receive
    the project flow; that continuing flow is capitalised at the owners'
    required return, not at the cost of capital of the project.
    """
    growth, required = inputs.terminal_growth, inputs.cost_of_equity
    if required <= growth:
        raise ValueError(
            f"the return the owners require ({required}) must exceed the growth after the horizon ({growth})"
        )
    # The project perpetuity is base * (1 + g) / (wacc - g); recover the base it grows from.
    base = plan.perpetuity * (plan.wacc - growth) / (1.0 + growth)
    last_year = plan.investor_flows_with_perpetuity[-1] - plan.perpetuity
    flows = [*plan.investor_flows_with_perpetuity[:-1], last_year + perpetuity_value(base, growth, required)]
    return net_present_value(required, flows)


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a share observed in n cases; it does not collapse when the share is 0 or 1."""
    share = successes / n
    centre = (share + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    # At the two ends the formula gives exactly 0 or 1; say so without rounding noise.
    low = 0.0 if successes == 0 else float(max(0.0, centre - half))
    high = 1.0 if successes == n else float(min(1.0, centre + half))
    return low, high


@dataclass(frozen=True)
class PlanSimulation:
    """Outcome of every iteration. The rate is NaN where the plan has no unique rate."""

    net_present_value: np.ndarray
    owners_net_present_value: np.ndarray
    project_irr: np.ndarray
    seed: int | None
    peak_funding_monthly: np.ndarray | None = None

    @property
    def iterations(self) -> int:
        return int(self.net_present_value.size)

    def summary(self) -> dict[str, float | int | None | dict[str, float]]:
        npv = self.net_present_value
        n = self.iterations
        project = self.project_irr[~np.isnan(self.project_irr)]
        positive = int(np.sum(npv > 0))
        return {
            "iterations": n,
            "npv_mean": float(np.mean(npv)),
            "npv_std": float(np.std(npv, ddof=1)) if n > 1 else 0.0,
            "npv_percentiles": {f"p{q}": float(np.percentile(npv, q)) for q in PERCENTILES},
            "share_npv_positive": positive / n,
            "share_npv_positive_interval": list(wilson_interval(positive, n)),
            "share_owners_npv_positive": float(np.mean(self.owners_net_present_value > 0)),
            "project_irr_median": float(np.median(project)) if project.size else None,
            "share_project_irr_unique": float(project.size / n),
            **(
                {"peak_funding_monthly_percentiles": {f"p{q}": float(np.percentile(self.peak_funding_monthly, q)) for q in PERCENTILES}}
                if self.peak_funding_monthly is not None
                else {}
            ),
        }


def simulate(
    sampler: Callable[[np.random.Generator], PlanInputs],
    iterations: int = 2000,
    seed: int | None = None,
    convention: CashFlowConvention = TEXTBOOK,
    peak_funding: Callable[[PlanInputs, FinancialPlan], float] | None = None,
) -> PlanSimulation:
    """Evaluate `iterations` plans drawn by `sampler`. The same seed gives the same result.

    `peak_funding`, when given, is called on every plan and its value (the most cash the plan needs
    in any month) is kept next to the net present value."""
    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    rng = np.random.default_rng(seed)
    npv = np.empty(iterations)
    owners = np.empty(iterations)
    project = np.full(iterations, np.nan)
    peaks = np.empty(iterations) if peak_funding is not None else None
    for i in range(iterations):
        inputs = sampler(rng)
        plan = financial_plan(inputs, convention)
        npv[i] = plan.net_present_value
        owners[i] = owners_net_present_value(plan, inputs)
        if plan.project_irr.status == "unique":
            project[i] = plan.project_irr.rate
        if peaks is not None:
            peaks[i] = peak_funding(inputs, plan)
    return PlanSimulation(
        net_present_value=npv,
        owners_net_present_value=owners,
        project_irr=project,
        seed=seed,
        peak_funding_monthly=peaks,
    )
