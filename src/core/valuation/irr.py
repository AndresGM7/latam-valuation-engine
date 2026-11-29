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

Method: two searches on flows scaled by their largest magnitude, merged. A
scan evaluates the net present value on 40,001 points across the domain and
refines by bisection every change of sign between neighbouring points; it does
not depend on the size of the flows. With x = 1 / (1 + r) the equation is also
a polynomial in x, and `numpy.roots` supplies its real positive roots, which
adds what the scan cannot see: tangencies, and pairs of roots closer than one
grid cell (about 0.02% of 1 + r). Each candidate is polished with a few Newton
steps.

Limit: two rates inside one grid cell are found only if `numpy.roots` resolves
them, which can fail when the flows span hundreds of orders of magnitude.

Numerical resolution, stated because floating point cannot do better:
- A candidate is a root when the net present value is zero within 1e-9 of the
  sum of the absolute discounted terms at that rate. A sequence whose value
  comes that close to zero without mathematically reaching it is therefore
  reported as having a rate.
- Two candidates closer than `tolerance` (1e-6 by default, one ten-thousandth
  of a percentage point) are one root. A tangency (a double root) counts once,
  and two distinct rates closer than that are not told apart.
"""

from __future__ import annotations

import math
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


def _scan(flows: Sequence[float], lower: float, upper: float) -> list[float]:
    """Rates where the net present value changes sign, found on a grid and refined by bisection.

    The grid is uniform in log(1 + r), 40,001 points across the domain. It does
    not depend on the conditioning of the polynomial, so it finds crossings that
    an eigenvalue solver loses when coefficients span hundreds of orders of
    magnitude. It cannot see a tangency or two crossings inside one cell;
    `numpy.roots` covers those cases when it can resolve them.
    """
    grid = np.expm1(np.linspace(np.log1p(lower), np.log1p(upper), 40001))
    x = 1.0 / (1.0 + grid)
    with np.errstate(over="ignore", invalid="ignore"):
        values = np.zeros_like(grid)
        for flow in reversed(flows):
            values = values * x + flow
    found = []
    for i in np.where(np.sign(values[:-1]) * np.sign(values[1:]) < 0)[0]:
        low, high = float(grid[i]), float(grid[i + 1])
        f_low = net_present_value(low, flows)
        for _ in range(200):
            mid = (low + high) / 2.0
            if mid in (low, high):
                break
            f_mid = net_present_value(mid, flows)
            if (f_mid > 0) == (f_low > 0):
                low, f_low = mid, f_mid
            else:
                high = mid
        found.append((low + high) / 2.0)
    return found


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
    # Scaling by the largest magnitude does not move the roots and avoids overflow.
    # After scaling, a flow whose discounted term cannot reach 1e-250 anywhere in
    # the domain (there x <= 1 / (1 + lower)) cannot move a root; it is dropped
    # so the solver stays finite.
    largest = max(abs(f) for f in flows)
    log_x_max = max(0.0, -math.log10(1.0 + lower))
    flows = [
        f / largest if f != 0 and math.log10(abs(f / largest)) + t * log_x_max >= -250.0 else 0.0
        for t, f in enumerate(flows)
    ]
    if len(np.trim_zeros(np.array(flows))) < 2:
        return IRRResult(status="none", rate=None, roots=(), sign_changes=changes)
    coefficients = np.trim_zeros(np.array(flows[::-1]), trim="f")
    try:
        candidates = np.roots(coefficients)
    except np.linalg.LinAlgError as exc:
        raise ValueError("the cash flows span too many orders of magnitude to solve reliably") from exc
    margin = 1e-6
    starts = [
        1.0 / x.real - 1.0
        for x in candidates
        if abs(x.imag) <= 1e-7 * max(1.0, abs(x.real)) and x.real > 0
    ]
    roots: list[float] = []
    for start in [*_scan(flows, lower, upper), *starts]:
        if not lower - margin <= start <= upper + margin:
            continue
        rate = float(_polish(max(start, lower), flows))
        # A root that lands just outside the domain by rounding is moved onto the bound;
        # it is kept only if the bound itself passes the residual test below.
        if lower - margin <= rate < lower:
            rate = lower
        elif upper < rate <= upper + margin:
            rate = upper
        if not lower <= rate <= upper:
            continue
        # The residual is judged against the size of the discounted terms at that rate:
        # near -100% the terms are huge and an absolute threshold would reject true roots.
        magnitude = sum(abs(flow) / (1.0 + rate) ** t for t, flow in enumerate(flows))
        if abs(net_present_value(rate, flows)) > 1e-9 * magnitude:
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
