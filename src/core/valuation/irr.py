"""Internal rate of return (tasa interna de retorno, TIR) over a complete cash flow sequence.

The sequence starts at period 0, so it must include the initial investment.
A rate r is a root when  sum_t flow_t / (1 + r)^t = 0.

Domain: only rates with  -1 < lower <= r <= upper  are admissible (by default
-99% to +1,000% per period). Within that domain a sequence can have no root,
exactly one, or several. This module never picks one of several roots: it
reports the status and lists them all, so the caller decides.

    status "unique"    -> `rate` is the only admissible root
    status "none"      -> no admissible root (Excel shows #NUM! in this case)
    status "multiple"  -> more than one admissible root; `rate` is None

Method: with x = 1 / (1 + r) the equation is a polynomial in x. Its real
positive roots are found with `numpy.roots` and each is polished with a few
Newton steps on the net present value. Two candidates closer than `tolerance`
(1e-6 by default) are one root, so a tangency (a double root) counts once.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True)
class IRRResult:
    status: Literal["unique", "none", "multiple"]
    rate: float | None
    roots: tuple[float, ...]
    sign_changes: int


def net_present_value(rate: float, cash_flows: Sequence[float]) -> float:
    """Present value at period 0 of flows dated 0, 1, 2, ..."""
    if rate <= -1.0:
        raise ValueError("rate must be greater than -100%")
    return float(sum(flow / (1.0 + rate) ** t for t, flow in enumerate(cash_flows)))


def _sign_changes(cash_flows: Sequence[float]) -> int:
    signs = [1 if f > 0 else -1 for f in cash_flows if f != 0]
    return sum(1 for a, b in zip(signs, signs[1:], strict=False) if a != b)


def _polish(rate: float, cash_flows: Sequence[float]) -> float:
    for _ in range(50):
        value = net_present_value(rate, cash_flows)
        slope = sum(-t * flow / (1.0 + rate) ** (t + 1) for t, flow in enumerate(cash_flows))
        if slope == 0:
            break
        step = value / slope
        candidate = rate - step
        if candidate <= -1.0:
            break
        rate = candidate
        if abs(step) < 1e-15:
            break
    return rate


def internal_rate_of_return(
    cash_flows: Sequence[float],
    *,
    lower: float = -0.99,
    upper: float = 10.0,
    tolerance: float = 1e-6,
) -> IRRResult:
    """All admissible internal rates of return of `cash_flows` (period 0 first)."""
    flows = [float(f) for f in cash_flows]
    if len(flows) < 2:
        raise ValueError("at least two cash flows are required (period 0 and period 1)")
    if not all(np.isfinite(flows)):
        raise ValueError("cash flows must be finite")
    if not -1.0 < lower < upper:
        raise ValueError("the domain must satisfy -1 < lower < upper")

    changes = _sign_changes(flows)
    if changes == 0:
        return IRRResult(status="none", rate=None, roots=(), sign_changes=0)

    # Polynomial in x = 1 / (1 + r): flow_0 + flow_1 x + ... + flow_n x^n, highest degree first.
    coefficients = np.trim_zeros(np.array(flows[::-1]), trim="f")
    scale = float(np.max(np.abs(flows)))
    roots: list[float] = []
    for x in np.roots(coefficients):
        if abs(x.imag) > 1e-7 * max(1.0, abs(x.real)) or x.real <= 0:
            continue
        rate = float(_polish(1.0 / x.real - 1.0, flows))
        if not lower <= rate <= upper:
            continue
        if abs(net_present_value(rate, flows)) > 1e-7 * scale:
            continue
        if all(abs(rate - known) > tolerance for known in roots):
            roots.append(rate)
    roots.sort()

    if not roots:
        return IRRResult(status="none", rate=None, roots=(), sign_changes=changes)
    if len(roots) == 1:
        return IRRResult(status="unique", rate=roots[0], roots=(roots[0],), sign_changes=changes)
    return IRRResult(status="multiple", rate=None, roots=tuple(roots), sign_changes=changes)


__all__ = ["IRRResult", "internal_rate_of_return", "net_present_value"]
