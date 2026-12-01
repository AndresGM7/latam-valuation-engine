"""Carrying tax losses forward.

A year with a loss pays no tax and leaves a loss that later profitable years
may deduct. Countries differ in three ways, and a `LossCarryforward` states
them:

- `years`: how many later years can use a loss (None: no limit);
- `cap_share`: the share of a year's taxable profit that brought-forward losses
  may offset (1.0: all of it; Brazil and Peru's system B cap it);
- `indexed`: whether the loss pool grows with inflation until it is used.

Losses are used oldest first. A loss still unused at the end of the projected
years is ignored, which understates value a little.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class LossCarryforward:
    years: int | None = None
    cap_share: float = 1.0
    indexed: bool = False

    def __post_init__(self) -> None:
        if self.years is not None and self.years < 1:
            raise ValueError("a loss must be usable for at least one later year")
        if not 0.0 < self.cap_share <= 1.0:
            raise ValueError("cap_share must be a fraction in (0, 1]")


def taxable_profit_after_losses(
    profits: Sequence[float],
    rule: LossCarryforward,
    inflation: Sequence[float] | None = None,
) -> list[float]:
    """Profit left to tax in each year once brought-forward losses are deducted.

    `inflation[t]` is the inflation of year t + 1; it is required when the rule
    is indexed and grows the unused losses from one year to the next.
    """
    if rule.indexed and (inflation is None or len(inflation) != len(profits)):
        raise ValueError("an indexed rule needs one inflation rate per year")
    pool: list[list[float]] = []  # [year the loss arose, amount still unused]
    taxable = []
    for t, profit in enumerate(profits):
        if rule.indexed and t > 0:
            for entry in pool:
                entry[1] *= 1.0 + inflation[t]  # type: ignore[index]
        if rule.years is not None:
            pool = [entry for entry in pool if t - entry[0] <= rule.years]
        if profit <= 0:
            taxable.append(0.0)
            if profit < 0:
                pool.append([t, -profit])
            continue
        allowance = profit * rule.cap_share
        used = 0.0
        for entry in pool:
            take = min(entry[1], allowance - used)
            entry[1] -= take
            used += take
            if used >= allowance:
                break
        pool = [entry for entry in pool if entry[1] > 0]
        taxable.append(profit - used)
    return taxable


__all__ = ["LossCarryforward", "taxable_profit_after_losses"]
