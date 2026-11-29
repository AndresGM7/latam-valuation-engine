"""Monte Carlo simulation over a base cash flow projection. Two modes, two functions.

`run_monte_carlo`  - PROJECT NET PRESENT VALUE
    VPN = sum of the simulated flows of the explicit horizon, discounted, minus
    the initial investment. There is NO terminal value. Use it for a project
    with a finite life.

`run_monte_carlo_enterprise_value`  - ENTERPRISE VALUE
    EV = discounted flows of the explicit horizon + a terminal value (Gordon
    growth on the last simulated flow). The initial investment is NOT
    subtracted. Use it for a going concern.

What is simulated, in both modes: the base flows are scaled by a random revenue
growth path and by a random cost growth path, each drawn from a triangular
distribution every year. Nothing else varies.

Taxes and working-capital turnover: the base flows must already be free cash
flows, after taxes and after the change in working capital. Neither mode has a
tax or a turnover input, so they have no effect here. To see their effect,
build the flows with `src.core.financiero` and simulate the resulting series.

Origin: the workbook macro `SIMULACION()` recalculated the sheet N times and
stored one net present value and two internal rates of return per iteration.
The workbook's net present value includes a perpetuity; that deterministic
chain is ported in `src.core.financiero`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..distributions.triangular import triangular_sample

# Each flow is multiplied by  1 - COST_ELASTICITY * (cumulative cost growth).
# The factor scales the flow whatever its sign: it lowers a positive flow and
# brings a negative one closer to zero. The original Python port introduced this
# constant without a source; it is kept as an explicit, documented
# simplification rather than a calibrated parameter.
COST_ELASTICITY = 0.1

IRR_LOWER, IRR_UPPER = -0.99, 10.0


@dataclass
class MonteCarloConfig:
    """Inputs shared by both modes. Growth bounds are yearly changes in %."""

    n_iterations: int = 10_000
    seed: int | None = 42
    horizon_years: int = 5

    # Used by the project mode only; same currency unit as the flows.
    inversion_inicial: float = 0.0

    # Discount rate in %, same currency as the flows.
    wacc_pct: float = 15.0

    growth_revenue_pesimista: float = -5.0
    growth_revenue_probable: float = 5.0
    growth_revenue_optimista: float = 20.0

    growth_costs_pesimista: float = 2.0
    growth_costs_probable: float = 4.0
    growth_costs_optimista: float = 10.0


@dataclass
class MonteCarloResult:
    """Project mode: net present value without terminal value.

    `tir_proy_samples` holds the internal rate of return of each sample over the
    complete sequence (initial investment first). It is NaN where the sample has
    no unique rate in the domain [-99%, +1,000%]; the three counters say why.
    """

    n_iterations: int
    vpn_samples: np.ndarray
    tir_proy_samples: np.ndarray
    n_tir_unique: int
    n_tir_none: int
    n_tir_several_sign_changes: int

    @property
    def vpn_mean(self) -> float:
        return float(np.mean(self.vpn_samples))

    @property
    def vpn_std(self) -> float:
        return float(np.std(self.vpn_samples))

    @property
    def vpn_p05(self) -> float:
        return float(np.percentile(self.vpn_samples, 5))

    @property
    def vpn_p50(self) -> float:
        return float(np.percentile(self.vpn_samples, 50))

    @property
    def vpn_p95(self) -> float:
        return float(np.percentile(self.vpn_samples, 95))

    def prob_exito_vpn_positivo(self) -> float:
        return float(np.mean(self.vpn_samples > 0))

    @property
    def share_without_unique_tir(self) -> float:
        return 1.0 - self.n_tir_unique / self.n_iterations

    def prob_exito_tir_supera_wacc(self, wacc_pct: float) -> float:
        """Share of ALL samples whose unique internal rate of return exceeds the rate.

        Samples without a unique rate count as not exceeding it.
        """
        with np.errstate(invalid="ignore"):
            return float(np.mean(self.tir_proy_samples > wacc_pct / 100.0))

    def _tir_stat(self, function, *args) -> float | None:
        valid = self.tir_proy_samples[~np.isnan(self.tir_proy_samples)]
        return float(function(valid, *args)) if valid.size else None

    def summary(self, wacc_pct: float | None = None) -> dict:
        """JSON-serializable summary. TIR statistics cover only samples with a unique rate."""
        return {
            "mode": "project_npv_without_terminal_value",
            "n_iterations": self.n_iterations,
            "vpn": {
                "mean": self.vpn_mean,
                "std": self.vpn_std,
                "p05": self.vpn_p05,
                "p50": self.vpn_p50,
                "p95": self.vpn_p95,
                "prob_positivo": self.prob_exito_vpn_positivo(),
            },
            "tir_proyecto": {
                "mean": self._tir_stat(np.mean),
                "std": self._tir_stat(np.std),
                "p05": self._tir_stat(np.percentile, 5),
                "p50": self._tir_stat(np.percentile, 50),
                "p95": self._tir_stat(np.percentile, 95),
                "prob_supera_wacc": self.prob_exito_tir_supera_wacc(wacc_pct or 0.0),
                "n_unique": self.n_tir_unique,
                "n_none": self.n_tir_none,
                "n_several_sign_changes": self.n_tir_several_sign_changes,
            },
        }


@dataclass
class EnterpriseValueResult:
    """Enterprise-value mode: explicit flows plus a Gordon-growth terminal value."""

    n_iterations: int
    ev_samples: np.ndarray
    explicit_pv_samples: np.ndarray
    terminal_pv_samples: np.ndarray

    @property
    def ev_mean(self) -> float:
        return float(np.mean(self.ev_samples))

    @property
    def ev_std(self) -> float:
        return float(np.std(self.ev_samples))

    def ev_percentile(self, q: float) -> float:
        return float(np.percentile(self.ev_samples, q))

    @property
    def terminal_share_mean(self) -> float | None:
        """Mean share of the terminal value in enterprise value, over samples with positive value.

        None when no sample has a positive enterprise value.
        """
        positive = self.ev_samples > 0
        if not positive.any():
            return None
        return float(np.mean(self.terminal_pv_samples[positive] / self.ev_samples[positive]))

    @property
    def n_negative_terminal_value(self) -> int:
        """Samples whose last flow is negative, which makes the terminal value negative."""
        return int(np.sum(self.terminal_pv_samples < 0))

    def summary(self) -> dict:
        return {
            "mode": "enterprise_value_with_terminal_value",
            "n_iterations": self.n_iterations,
            "ev": {
                "mean": self.ev_mean,
                "std": self.ev_std,
                "p05": self.ev_percentile(5),
                "p50": self.ev_percentile(50),
                "p95": self.ev_percentile(95),
            },
            "terminal_share_mean": self.terminal_share_mean,
            "n_negative_terminal_value": self.n_negative_terminal_value,
        }


def _simulate_flows(flujos_base: np.ndarray, config: MonteCarloConfig) -> np.ndarray:
    """N simulated flow paths, shape (n_iterations, horizon_years).

    Invariant: when every growth draw is 0 the paths equal the base flows.
    """
    if flujos_base.shape[0] != config.horizon_years:
        raise ValueError(
            f"flujos_base length ({flujos_base.shape[0]}) != "
            f"horizon_years ({config.horizon_years})"
        )
    rng = np.random.default_rng(config.seed)
    shape = (config.n_iterations, config.horizon_years)
    growth_rev = triangular_sample(
        n=config.n_iterations * config.horizon_years,
        pessimistic=config.growth_revenue_pesimista / 100.0,
        probable=config.growth_revenue_probable / 100.0,
        optimistic=config.growth_revenue_optimista / 100.0,
        rng=rng,
    ).reshape(shape)
    growth_cost = triangular_sample(
        n=config.n_iterations * config.horizon_years,
        pessimistic=config.growth_costs_pesimista / 100.0,
        probable=config.growth_costs_probable / 100.0,
        optimistic=config.growth_costs_optimista / 100.0,
        rng=rng,
    ).reshape(shape)

    revenue_factor = np.cumprod(1.0 + growth_rev, axis=1)
    cost_factor = 1.0 - (np.cumprod(1.0 + growth_cost, axis=1) - 1.0) * COST_ELASTICITY
    return np.tile(flujos_base, (config.n_iterations, 1)) * revenue_factor * cost_factor


def _discount_factors(config: MonteCarloConfig) -> np.ndarray:
    years = np.arange(1, config.horizon_years + 1)
    return 1.0 / (1.0 + config.wacc_pct / 100.0) ** years


def _vectorized_irr(sequences: np.ndarray) -> tuple[np.ndarray, int, int, int]:
    """Internal rate of return of each row (period 0 first).

    A rate is reported only for rows whose flows change sign exactly once: by
    Descartes' rule such a row has at most one rate above -100%, so it is unique
    when it falls in the domain. Rows with no sign change have no rate. Rows with
    several sign changes may have several rates; none is chosen and the row is
    counted separately (solve such a sequence with `internal_rate_of_return`).
    """
    n = sequences.shape[0]
    signs = np.sign(sequences)
    changes = np.zeros(n, dtype=int)
    last = np.zeros(n)
    for column in signs.T:
        nonzero = column != 0
        changes += (nonzero & (last != 0) & (column != last)).astype(int)
        last = np.where(nonzero, column, last)

    rates = np.full(n, np.nan)
    single = changes == 1
    if single.any():
        rows = sequences[single]
        # Scaling a row by its largest magnitude leaves its rate unchanged and avoids overflow.
        rows = rows / np.max(np.abs(rows), axis=1, keepdims=True)

        def npv(rate: np.ndarray) -> np.ndarray:
            # Horner evaluation in x = 1 / (1 + rate).
            x = 1.0 / (1.0 + rate)
            total = rows[:, -1].copy()
            for column in range(rows.shape[1] - 2, -1, -1):
                total = total * x + rows[:, column]
            return total

        def size(rate: np.ndarray) -> np.ndarray:
            x = 1.0 / (1.0 + rate)
            total = np.abs(rows[:, -1])
            for column in range(rows.shape[1] - 2, -1, -1):
                total = total * x + np.abs(rows[:, column])
            return total

        low = np.full(rows.shape[0], IRR_LOWER)
        high = np.full(rows.shape[0], IRR_UPPER)
        f_low, f_high = npv(low), npv(high)
        # A value that is zero within rounding at a bound is a root at that bound.
        # An overflowing value keeps its sign and can still bracket a root; it cannot be a root.
        usable = ~np.isnan(f_low) & ~np.isnan(f_high)
        at_low = np.isfinite(f_low) & (np.abs(f_low) <= 1e-9 * size(low))
        at_high = np.isfinite(f_high) & (np.abs(f_high) <= 1e-9 * size(high))
        bracketed = usable & (np.sign(f_low) != np.sign(f_high)) & ~at_low & ~at_high
        for _ in range(40):  # interval 10.99 / 2^40: about 1e-11
            mid = (low + high) / 2.0
            f_mid = npv(mid)
            same = np.sign(f_mid) == np.sign(f_low)
            low = np.where(same, mid, low)
            f_low = np.where(same, f_mid, f_low)
            high = np.where(same, high, mid)
        solved = np.where(bracketed, (low + high) / 2.0, np.nan)
        solved = np.where(at_low, IRR_LOWER, solved)
        solved = np.where(at_high & ~at_low, IRR_UPPER, solved)
        rates[single] = solved

    n_unique = int(np.sum(~np.isnan(rates)))
    n_several = int(np.sum(changes > 1))
    return rates, n_unique, n - n_unique - n_several, n_several


def run_monte_carlo(
    flujos_base: np.ndarray,
    config: MonteCarloConfig,
    inversion_inicial: float | None = None,
) -> MonteCarloResult:
    """PROJECT MODE: net present value over the explicit horizon, without terminal value.

    Args:
        flujos_base: free cash flows of years 1..horizon (after taxes and after
            the change in working capital), in the currency of the discount rate.
        config: number of iterations, seed, discount rate and growth bounds.
        inversion_inicial: investment at year 0; defaults to the one in `config`.

    Invariant: with a fixed seed and degenerate distributions (every growth
    draw equal to 0) each sample equals
        sum_t flujos_base[t] / (1 + wacc)^(t+1) - inversion_inicial.
    """
    if inversion_inicial is None:
        inversion_inicial = config.inversion_inicial
    flows = _simulate_flows(flujos_base, config)
    vpn_samples = (flows * _discount_factors(config)).sum(axis=1) - inversion_inicial

    sequences = np.column_stack([np.full(config.n_iterations, -float(inversion_inicial)), flows])
    rates, n_unique, n_none, n_several = _vectorized_irr(sequences)
    return MonteCarloResult(
        n_iterations=config.n_iterations,
        vpn_samples=vpn_samples,
        tir_proy_samples=rates,
        n_tir_unique=n_unique,
        n_tir_none=n_none,
        n_tir_several_sign_changes=n_several,
    )


def run_monte_carlo_enterprise_value(
    flujos_base: np.ndarray,
    config: MonteCarloConfig,
    terminal_growth_pct: float,
) -> EnterpriseValueResult:
    """ENTERPRISE-VALUE MODE: explicit flows plus a terminal value.

        EV = sum_t flow_t / (1 + wacc)^t  +  flow_T * (1 + g) / (wacc - g) / (1 + wacc)^T

    Assumptions: the terminal value is a Gordon growth perpetuity on the LAST
    simulated flow, with no normalisation and no fade; `g` and the discount rate
    are fixed across samples; `config.inversion_inicial` is ignored. Growth
    must be above -100%. A sample whose last flow is negative has a negative
    terminal value; the result counts those samples.
    """
    wacc = config.wacc_pct / 100.0
    growth = terminal_growth_pct / 100.0
    if growth <= -1.0:
        raise ValueError("The terminal growth must be greater than -100%.")
    if wacc <= growth:
        raise ValueError(
            f"The discount rate ({config.wacc_pct}%) must exceed the terminal growth ({terminal_growth_pct}%)."
        )
    flows = _simulate_flows(flujos_base, config)
    explicit = (flows * _discount_factors(config)).sum(axis=1)
    terminal = flows[:, -1] * (1.0 + growth) / (wacc - growth) / (1.0 + wacc) ** config.horizon_years
    return EnterpriseValueResult(
        n_iterations=config.n_iterations,
        ev_samples=explicit + terminal,
        explicit_pv_samples=explicit,
        terminal_pv_samples=terminal,
    )


__all__ = [
    "COST_ELASTICITY",
    "MonteCarloConfig",
    "MonteCarloResult",
    "EnterpriseValueResult",
    "run_monte_carlo",
    "run_monte_carlo_enterprise_value",
]
