"""Loan with a fixed payment (French amortisation). Port of the workbook sheet `Credito`.

Workbook formulas:
    payment      = PMT(rate, periods, -principal)
    interest_t   = balance_{t-1} * rate
    principal_t  = payment - interest_t
    balance_t    = balance_{t-1} - principal_t

The rate is the effective rate per period (annual in the workbook).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class CreditRow:
    """One period of the amortisation schedule."""

    period: int
    balance: float
    payment: float
    interest: float
    principal: float


def fixed_payment(principal: float, rate: float, periods: int) -> float:
    """Constant payment that repays `principal` in `periods` at `rate` per period."""
    if periods <= 0:
        raise ValueError("periods must be positive")
    if rate <= -1.0:
        raise ValueError("rate must be greater than -100%")
    if rate == 0.0:
        return principal / periods
    # 1 - (1 + rate)^-periods, computed without cancellation for rates near zero.
    denominator = -math.expm1(-periods * math.log1p(rate))
    if denominator == 0.0:
        return principal / periods
    return principal * rate / denominator


def amortization_schedule(principal: float, rate: float, periods: int) -> list[CreditRow]:
    """Schedule from period 0 (the disbursement) to `periods`."""
    payment = fixed_payment(principal, rate, periods)
    rows = [CreditRow(period=0, balance=principal, payment=0.0, interest=0.0, principal=0.0)]
    balance = principal
    for period in range(1, periods + 1):
        interest = balance * rate
        repaid = payment - interest
        balance -= repaid
        rows.append(CreditRow(period=period, balance=balance, payment=payment, interest=interest, principal=repaid))
    return rows


__all__ = ["CreditRow", "fixed_payment", "amortization_schedule"]
