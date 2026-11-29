"""Time `run_monte_carlo` and print the method and the environment with the result.

Run from the project root:
    python scripts/benchmark_monte_carlo.py [iterations] [repeats]

Method: one untimed warm-up call, then `repeats` timed calls of
`run_monte_carlo` on a five-year cash flow vector with a fixed seed, using
`time.perf_counter`. The median, minimum and maximum wall-clock times are
reported. Sampling and discounting are included; importing NumPy is not.
"""

from __future__ import annotations

import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.valuation import MonteCarloConfig, run_monte_carlo  # noqa: E402


def main() -> None:
    iterations = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    repeats = int(sys.argv[2]) if len(sys.argv) > 2 else 21
    flows = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
    config = MonteCarloConfig(n_iterations=iterations, seed=42, wacc_pct=12.0, inversion_inicial=300.0)

    run_monte_carlo(flows, config)
    samples_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        run_monte_carlo(flows, config)
        samples_ms.append((time.perf_counter() - start) * 1000.0)

    print(f"iterations={iterations} horizon_years={config.horizon_years} repeats={repeats}")
    print(
        f"median_ms={statistics.median(samples_ms):.2f} "
        f"min_ms={min(samples_ms):.2f} max_ms={max(samples_ms):.2f}"
    )
    print(
        f"python={platform.python_version()} numpy={np.__version__} "
        f"machine={platform.machine()} system={platform.system()} {platform.release()}"
    )


if __name__ == "__main__":
    main()
