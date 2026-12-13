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

Defaults (U.S. dollars; Damodaran, July 2026 edition, sheet "ERPs by
country"; risk-free rate = the U.S. Treasury 10-year rate of 4.45% that the same
edition's implied-premium calculator uses, so the rate and the premiums share one
valuation date. Today's yield is higher: pass your own `rf` when your valuation date differs):

<!-- BEGIN GENERATED: defaults-table -->
| Variable | Meaning | Colombia | Argentina | United States |
|----------|---------|---------:|----------:|--------------:|
| `rf` | Risk-free rate | 4.45% | 4.45% | 4.45% |
| total ERP | Mature premium + CRP (column E) | 6.92% | 13.48% | 4.42% |
| `CRP` | Country risk premium (column F) | 2.72% | 9.28% | 0.22% |
| default spread | Rating-based (column D) | 1.75% | 5.97% | 0.22% |
| `kd` | `rf` + default spread | 6.20% | 10.42% | 4.67% |

In that edition the mature market premium is 4.20%, and total ERP minus CRP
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

There are two modes, in two functions, and they answer different questions:

| | `run_monte_carlo` | `run_monte_carlo_enterprise_value` |
|---|---|---|
| Result | Project net present value | Enterprise value |
| Terminal value | None | Gordon growth on the last simulated flow |
| Initial investment | Subtracted | Ignored |
| Internal rate of return | Over the whole sequence, for samples with one sign change and a rate in the domain | Not computed |

What varies in both: the base flows are scaled by a random revenue growth path
and a random cost growth path. Nothing else varies. Each flow is multiplied by
`1 - 0.1 x cumulative cost growth`, whatever its sign: the factor lowers a
positive flow and brings a negative one closer to zero. The 0.1 has no source;
it is a stated simplification.

Taxes and working-capital turnover have no effect in either mode, because
neither has such an input: the flows passed in must already be free cash
flows, after taxes and after the change in working capital. Build them with
`src.core.financiero` to see the effect of a tax rate or of turnover days.

Invariant of the project mode, enforced by a test: with a fixed seed and
degenerate distributions every sample equals the independent discount of the
explicit flows minus the initial investment.

Timing: On an Apple M2 with Python 3.12.9 and NumPy 2.5.5, 100,000 iterations of the project mode took a median of about 67 ms, including one internal rate of return per sample (21 timed calls after one warm-up, `time.perf_counter`). The
figure depends on the machine; `scripts/benchmark_monte_carlo.py` prints the
method, the timings and the environment.

## 3. Free cash flow, net present value and internal rate of return

```
VPN = Σ FCF_year_n / (1 + rate)^n − Initial_Investment        n = 1..N
```

`run_monte_carlo` takes the free cash flows as given and exposes `VPN_mean`,
`VPN_p05`, `VPN_p50`, `VPN_p95` and `P(VPN > 0)`.

For company scenarios, `src/core/valuation/cases.py` projects free cash flow
from revenue, margin, depreciation, capital expenditure and working capital,
and `dcf_valuation` adds a terminal value and the bridge to equity.

**Internal rate of return (TIR).** `internal_rate_of_return` works on the
complete sequence, initial investment included. Only rates between −99% and
+1,000% per period are admissible. The function reports one of three outcomes
and never picks a rate arbitrarily:

| Status | Meaning |
|---|---|
| `unique` | Exactly one admissible rate |
| `none` | No admissible rate (Excel shows `#NUM!`) |
| `multiple` | Several admissible rates; all are listed and none is chosen |

In the Monte Carlo, a rate is reported only for samples whose flows change
sign exactly once; the other samples are counted, not solved.

## 4. The workbook's financial chain

`src/core/financiero/` ports the chain of the original workbook:

```
loan table → income statement (PyG) → working capital (KTNO) → free cash flow (FCL)
```

`financial_plan` runs it end to end. The loan finances a share of the year-0
outlay, its interest enters the income statement, working capital follows
turnover days, and the free cash flow is valued with a perpetuity on the last
year. Because a perpetuity means the business continues, the valuation
series of the default convention does not liquidate working capital in the
last year: it funds the working capital that terminal growth requires.

**Golden test.** `tests/golden/workbook_run_483542c4.json` records one fixed
run of the workbook (the values cached in the file whose SHA-256 starts with
`483542c4`): 24 inputs and 31 outputs, each with its cell address and formula.
Before being accepted, every output was recomputed from the inputs with
arithmetic written from the cell formulas, independently of Excel and of the
port; the largest relative difference was about 1e-15. The port must match
every component within a relative tolerance of 1e-9. The workbook itself is
not distributed.

**Two conventions.** The workbook departs from a textbook free cash flow in
three ways. The port reproduces them only under `WORKBOOK_2016`, which the
golden test uses; the default, `TEXTBOOK`, does not:

| | `WORKBOOK_2016` (as in the workbook) | `TEXTBOOK` (default) |
|---|---|---|
| EBITDA | Operating profit + depreciation + loan principal repaid | Operating profit + depreciation |
| Taxes in the cash flow | Those of the income statement, after interest | Operating taxes, independent of financing |
| Working capital in the last year | Recovery multiplied by zero | Recovered |

Under `WORKBOOK_2016` the investor cash flow adds the interest tax shield on
top of taxes that already reflect interest, so the shield is counted twice.
In the recorded run both of Excel's `IRR` cells show `#NUM!`; the port reports
`none` for both series.

## 5. Sources of truth

Macro snapshots live in `data/macro/{country}.yaml`, with a comment per field
naming its origin.

These files are refreshed by hand and several fields are marked as
placeholders pending verification. The WACC defaults do not read them: they
come from the dated constants in `src/core/valuation/wacc.py`. Company
scenarios keep their own inputs, each with source, locator and date, in
`data/cases/` and `data/sources/sources.yaml`.

## 6. Original workbook → Python port

| Original (VBA / XLSM) | New (Python) |
|-----------------------|--------------|
| `Module1.TRIANGULAR()` | `core.distributions.triangular_sample` |
| `Module2.SIMULACION()` loop | `core.valuation.run_monte_carlo` (vectorized) |
| Sheet `Credito`, Excel `PMT()` | `core.financiero.fixed_payment`, `amortization_schedule` |
| Sheet `PyG` | `core.financiero.income_statement` |
| Sheet `KTNO` | `core.financiero.working_capital` |
| Sheet `FCL` | `core.financiero.free_cash_flow`, `financial_plan` |
| Sheets `Panel`, `Patrones-CANVAS`, tables of `KTNO` and `Canales` | `core.canvas.workshop_2016` (as it is), `core.canvas.questionnaire` (recommended) |
| Sheet `Simulacion` | `core.canvas.simulation.simulate` |
| Excel `IRR()` | `core.valuation.internal_rate_of_return` |
| Excel `=RAND()*(max-min)+min` | `numpy.random.uniform` |
| Excel cell ranges | Pydantic models |
| Hardcoded macros | CLI / API |

The original workbook and its VBA modules are not distributed with this
repository; see [`THIRD_PARTY.md`](../THIRD_PARTY.md).

## 7. From the canvas to the numbers

The workbook's panel asks about the business in the vocabulary of the canvas
and its sheets turn the answers into the inputs of the chain of section 4.
`core.canvas.workshop_2016` reproduces that translation and is checked against
the same recorded run: from the answers typed in the panel and the values the
random cells held, it gives the 24 chain inputs Excel cached, and 2,000 seeded
iterations agree with the 500 the workbook stored (mean and share of positive
outcomes within four standard errors, dispersion within 15%).

`core.canvas.questionnaire` is the model the project recommends. What it asks,
how it differs from the workbook and why, its country defaults and a worked
example are in [`questionnaire.md`](questionnaire.md).

Two additions to the chain serve it. `PlanInputs.capex` is the capital
expenditure of the years after year 0, for assets whose life ends inside the
horizon. `PlanInputs.terminal_capex` is the yearly reinvestment assumed after
the horizon: the perpetuity grows from the flow of year n with that
reinvestment in place of whatever year n spent, while year n itself keeps what
it spent. Without it, a perpetuity keeps the tax saving of assets that are
never replaced.

`PlanInputs.loss_carryforward` applies a rule for carrying tax losses forward
(`core.financiero.tax_losses`): the years a loss can be used, the share of a
year's profit it may offset, and whether it grows with inflation
(`PlanInputs.inflation`). Losses are used oldest first. The statement carries
forward its losses after interest, and the operating taxes of the free cash
flow carry forward the operating losses, so the tax saving from interest is
still the difference between the two. Without a rule the chain is the
workbook's: a loss creates no tax credit.
