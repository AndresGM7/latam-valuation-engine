# Methodology

How this engine builds a DCF, line by line.

## 1. WACC with country risk

```
WACC = ke · (E/V) + kd · (1 − t) · (D/V)
```

The cost of equity adds country risk in one of two ways, never both:

```
Path A:  ke = rf + β · total_ERP                  (total ERP = mature ERP + CRP)
Path B:  ke = rf + β · mature_ERP + CRP
```

Path A scales the country risk premium by beta; Path B adds it in full. Using a
total ERP and a separate CRP together counts the premium twice, and the input
model rejects that combination. Unknown inputs are rejected too.

Defaults (U.S. dollars; Damodaran, January 2026 edition, sheet "ERPs by
country"; risk-free rate = U.S. Treasury 10-year par yield of 2025-12-31):

<!-- BEGIN GENERATED: defaults-table -->
| Variable | Meaning | Colombia | Argentina | United States |
|----------|---------|---------:|----------:|--------------:|
| `rf` | Risk-free rate | 4.18% | 4.18% | 4.18% |
| total ERP | Mature premium + CRP (column E) | 7.08% | 13.94% | 4.46% |
| `CRP` | Country risk premium (column F) | 2.85% | 9.71% | 0.23% |
| default spread | Rating-based (column D) | 1.87% | 6.37% | 0.23% |
| `kd` | `rf` + default spread | 6.05% | 10.55% | 4.41% |

In that edition the mature market premium is 4.23%, and total ERP minus CRP
equals it for every country; a unit test enforces this.
<!-- END GENERATED: defaults-table -->

The country risk
premium is Damodaran's rating-based default spread scaled by relative equity
volatility. It is not an EMBI spread: the EMBI series is an optional,
user-supplied input (see `data/macro/EMBI_LATAM_README.md`).

**Currency.** All defaults are dollar rates. To discount cash flows in another
currency, restate the rate with the expected inflation differential
(`convert_rate_between_currencies`):

```
rate_local = (1 + rate_USD) · (1 + inflation_local) / (1 + inflation_USD) − 1
```

**Cost of debt.** `rf` plus the sovereign default spread prices the
government's credit risk. A company should use its own borrowing spread when it
is known.

## 2. Triangular Monte Carlo

Why triangular?

For a normal distribution you need mean + variance from historical
data. For early-stage SMEs, you don't have 30 years of revenue. You
have:

- **A pessimistic scenario** (the bear case from your last committee)
- **A probable scenario** (your base case)
- **An optimistic scenario** (the bull case)

This is exactly what the triangular distribution captures:

```
if R < (b−a)/(c−a):
    X = a + √(R · (c−a) · (b−a))
else:
    X = c − √((1−R) · (c−a) · (c−b))
```

That is the formula of the original VBA `Module1.TRIANGULAR()`, ported
to NumPy.

Timing: on an Apple M2 with Python 3.12.9 and NumPy 2.5.5, 100,000
iterations over a five-year vector took a median of about 11 ms (21 timed
calls after one warm-up, `time.perf_counter`). The figure depends on the
machine; `scripts/benchmark_monte_carlo.py` prints the method, the timings and
the environment.

Scope: `run_monte_carlo` simulates the net present value of a project over the
explicit horizon. It adds no terminal value, varies only the growth of the
cash flows, and does not use the tax rate or the turnover fields of its
configuration. Its "TIR" outputs are a linear proxy, not a solved internal rate
of return.

## 3. Free Cash Flow → VPN

```
VPN = Σ FCF_year_n / (1 + WACC)^n − Initial_Investment        n = 1..5
```

`run_monte_carlo` takes the free cash flows as given and exposes `VPN_mean`,
`VPN_p05`, `VPN_p50`, `VPN_p95` and `P(VPN > 0)`. Building those cash flows
from an income statement (revenue, costs, taxes, working capital) is the part
of the workbook that has not been ported yet.

For company scenarios, `src/core/valuation/cases.py` projects free cash flow
from revenue, margin, depreciation, capital expenditure and working capital,
and `dcf_valuation` adds a terminal value and the bridge to equity.

## 4. Sources of truth

Macro snapshots live in `data/macro/{country}.yaml`, with a comment per field
naming its origin.

These files are refreshed by hand and several fields are marked as
placeholders pending verification. The WACC defaults do not read them: they
come from the dated constants in `src/core/valuation/wacc.py`. Company
scenarios keep their own inputs, each with source, locator and date, in
`data/cases/` and `data/sources/sources.yaml`.

## 5. Original VBA → Python port

| Original (VBA / XLSM) | New (Python) |
|-----------------------|--------------|
| `Module1.TRIANGULAR()` | `core.distributions.triangular_sample` |
| `Module2.SIMULACION()` loop | `core.valuation.run_monte_carlo` (vectorized) |
| Excel `PMT()` for amortización | not ported yet |
| Excel `=RAND()*(max-min)+min` | `numpy.random.uniform` |
| Excel cell ranges | Pydantic models |
| Hardcoded macros | CLI / API |

The original workbook and its VBA modules are not distributed with this
repository; see [`THIRD_PARTY.md`](../THIRD_PARTY.md).
