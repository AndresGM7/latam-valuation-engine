"""Run a financial plan many times with random inputs and summarise the outcomes.

A sampler turns a random generator into one set of plan inputs; `simulate`
calls it once per iteration and keeps the net present value and the two rates
of return of each plan. The summary reports ranges, not a single number: the
point of the exercise is to see how wide the outcome is and how often it is
negative.

Two questions are answered with a present value, which always exists, rather
than with a rate of return, which may not: "is the project worth more than it
costs at the cost of capital" (net present value of the project flows) and "do
the owners earn their required return" (present value of the flows to the
owners at that return). A rate of return is kept only when the plan has exactly
one between -99% and 1,000% (see `src/core/valuation/irr.py`); the summary says
in what share of the iterations that happened.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..financiero import TEXTBOOK, CashFlowConvention, PlanInputs, financial_plan
from ..valuation.irr import net_present_value

PERCENTILES = (5, 25, 50, 75, 95)


@dataclass(frozen=True)
class PlanSimulation:
    """Outcome of every iteration. Rates are NaN where the plan has no unique rate."""

    net_present_value: np.ndarray
    equity_net_present_value: np.ndarray
    project_irr: np.ndarray
    investor_irr: np.ndarray
    seed: int | None

    @property
    def iterations(self) -> int:
        return int(self.net_present_value.size)

    def summary(self) -> dict[str, float | int | None | dict[str, float]]:
        npv = self.net_present_value
        n = self.iterations
        project = self.project_irr[~np.isnan(self.project_irr)]
        investor = self.investor_irr[~np.isnan(self.investor_irr)]
        share_positive = float(np.mean(npv > 0))
        return {
            "iterations": n,
            "npv_mean": float(np.mean(npv)),
            "npv_std": float(np.std(npv, ddof=1)) if n > 1 else 0.0,
            "npv_percentiles": {f"p{q}": float(np.percentile(npv, q)) for q in PERCENTILES},
            "share_npv_positive": share_positive,
            # Half-width of a 95% interval for that share, from the binomial standard error.
            "share_npv_positive_margin": float(1.96 * np.sqrt(share_positive * (1.0 - share_positive) / n)),
            "share_equity_npv_positive": float(np.mean(self.equity_net_present_value > 0)),
            "project_irr_median": float(np.median(project)) if project.size else None,
            "share_project_irr_unique": float(project.size / n),
            "investor_irr_median": float(np.median(investor)) if investor.size else None,
            "share_investor_irr_unique": float(investor.size / n),
        }


def simulate(
    sampler: Callable[[np.random.Generator], PlanInputs],
    iterations: int = 2000,
    seed: int | None = None,
    convention: CashFlowConvention = TEXTBOOK,
) -> PlanSimulation:
    """Evaluate `iterations` plans drawn by `sampler`. The same seed gives the same result."""
    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    rng = np.random.default_rng(seed)
    npv = np.empty(iterations)
    equity = np.empty(iterations)
    project = np.full(iterations, np.nan)
    investor = np.full(iterations, np.nan)
    for i in range(iterations):
        inputs = sampler(rng)
        plan = financial_plan(inputs, convention)
        npv[i] = plan.net_present_value
        equity[i] = net_present_value(inputs.cost_of_equity, plan.investor_flows_with_perpetuity)
        if plan.project_irr.status == "unique":
            project[i] = plan.project_irr.rate
        if plan.investor_irr.status == "unique":
            investor[i] = plan.investor_irr.rate
    return PlanSimulation(
        net_present_value=npv,
        equity_net_present_value=equity,
        project_irr=project,
        investor_irr=investor,
        seed=seed,
    )
