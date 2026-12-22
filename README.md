# latam-valuation-engine

**The DCF toolkit that respects country risk.**
DCF + Monte Carlo + Latam-specific WACC for Colombia & Argentina.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)

---

## Status

Release `v0.2.0` contained figures and statements that did not hold up against
their sources. They are listed, with corrections, in
[`docs/ERRATA.md`](docs/ERRATA.md). Third-party material and data are
inventoried in [`THIRD_PARTY.md`](THIRD_PARTY.md).

## The idea

A discount rate built for a U.S. company understates the cost of capital of a
company exposed to Latin American sovereign risk. This engine makes the country
risk premium an explicit, sourced input.

Default WACC for the same business (unlevered beta 1.2, 30% debt to total
capital), in U.S. dollars:

<!-- BEGIN GENERATED: default-wacc-table -->
| Country | WACC | Cost of equity |
|---------|-----:|---------------:|
| United States | 9.19% | 11.55% |
| Colombia | 11.76% (+2.56 pp) | 15.07% |
| Argentina | 19.62% (+10.43 pp) | 25.13% |
<!-- END GENERATED: default-wacc-table -->

Inputs: Damodaran's country risk premiums, July 2026 edition, and the U.S.
Treasury 10-year rate of his July 2026 calculation (4.45%). Each default cites its edition and cell in
`src/core/valuation/wacc.py`. The table, the Quickstart and every engine figure
in `docs/` are written by `python scripts/generate_docs.py`; the test suite
fails if they drift from the code.

These are model outputs under stated inputs. They are not forecasts, and the
company scenarios in `docs/cases/` are not validated against any analyst.

---

## What it does

1. **WACC with country risk premium** — two mutually exclusive paths
   (total equity risk premium, or mature premium plus an explicit country
   risk premium) for seven countries, with dated Damodaran inputs and a
   currency conversion for the resulting rate.
2. **Vectorized Monte Carlo in two separate modes** — `run_monte_carlo`
   gives a project net present value over the explicit horizon, without
   terminal value, and an internal rate of return for the samples that
   have exactly one;
   `run_monte_carlo_enterprise_value` adds a Gordon-growth terminal value.
   Neither has tax or working-capital inputs: the flows you pass must
   already be free cash flows. On an Apple M2 with Python 3.12.9 and
   NumPy 2.5.5, 100,000 iterations of the project mode took a median of
   about 67 ms; measure it with `python scripts/benchmark_monte_carlo.py`.
3. **Business Model Canvas schema** — JSON Schema 2020-12 for the 9
   Osterwalder blocks, validated with Pydantic.
4. **Macro snapshots** — `data/macro/{colombia,argentina}.yaml`. Several
   fields are marked as placeholders pending verification; the WACC
   defaults do not read them.
5. **Open API** — REST endpoints for DCF, WACC, macro snapshot.
   Deployable as a microservice or embeddable as a Python library.
6. **Sourced company scenarios** — `data/cases/*.yaml` separate facts
   (with source, locator and date) from assumptions and from unverified
   third-party figures. See `docs/cases/`.
7. **From the canvas to the numbers** — a questionnaire in the vocabulary
   of the business model canvas (segment, price, people, assets, channels,
   payment terms) becomes a plan of three to ten years in local currency: central
   case, simulated range, sensitivity table and checks against outside
   references. Country defaults for Argentina, Brazil, Chile, Colombia,
   Mexico and Peru carry their source and date. The share of the market a
   business will win has no default: it is the user's assumption and is
   treated as one. The result is an estimate, not an appraisal. See
   [`docs/questionnaire.md`](docs/questionnaire.md).

---

## Quickstart

<!-- BEGIN GENERATED: quickstart -->
```bash
git clone https://github.com/AndresGM7/latam-valuation-engine.git
cd latam-valuation-engine
pip install -e .

# WACC for a Colombian business (unlevered beta 1.2, 30% debt)
python -c "
from src.core.valuation import wacc_from_defaults, Country
r = wacc_from_defaults(Country.COLOMBIA, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
print(f'CO WACC: {r.wacc_pct:.2f}%  Ke: {r.cost_of_equity_pct:.2f}%')
"
# CO WACC: 11.76%  Ke: 15.07%

# 10,000-iteration Monte Carlo of a project NPV (five years, no terminal value)
python -c "
import numpy as np
from src.core.valuation import MonteCarloConfig, run_monte_carlo
flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
cfg = MonteCarloConfig(n_iterations=10_000, wacc_pct=11.76, inversion_inicial=300.0)
res = run_monte_carlo(flujos, cfg)
print(f'VPN mean: {res.vpn_mean:.1f}M  P(VPN>0): {res.prob_exito_vpn_positivo():.1%}')
"
# VPN mean: 104.5M  P(VPN>0): 100.0%
```
<!-- END GENERATED: quickstart -->

## API

```bash
# Start the service
uvicorn src.api.main:app --reload

# Try the live API
curl -X POST http://localhost:8000/api/v1/valuation/dcf \
  -H "Content-Type: application/json" \
  -d '{
    "country": "CO",
    "flujos_base": [50, 70, 95, 120, 150],
    "inversion_inicial": 300,
    "beta_unlevered": 1.2,
    "debt_to_total_capital_pct": 30
  }'
```

```bash
# Evaluate a business-model questionnaire (answers in local currency)
curl -X POST "http://localhost:8000/api/v1/canvas/plan?iterations=2000&seed=0" \
  -H "Content-Type: application/json" \
  -d @examples/questionnaire_lunch_shop_co.json

# Country defaults and their sources
curl http://localhost:8000/api/v1/canvas/countries/co

# Industry names that enable the market-return and margin checks
curl http://localhost:8000/api/v1/canvas/industries
```

The canvas wizard (`frontend/`, `npm run dev`) asks the same questions, each
in the step of its canvas block (industry, first year and financing, which
belong to no block, beside the cost structure), and sends them to
`POST /api/v1/canvas/plan`;
`node frontend/scripts/check-plan.mjs http://localhost:8000` checks that the
engine accepts the bodies the wizard builds.

Interactive docs at `http://localhost:8000/docs`.

---

## Origins

This engine ports and extends the DCF + Monte Carlo model from the
**"Trascender — Emprendimiento y Finanzas"** workshop and its companion
Excel workbook (`PlaneaciónFra CANVAS.xlsm`), whose macros
`Module1.TRIANGULAR()` and `Module2.SIMULACION()` were the starting point.
The workbook and its macros are not distributed here: see
[`THIRD_PARTY.md`](THIRD_PARTY.md).

The Python port is vectorized with NumPy, uses named parameters instead
of cell references, and can be deployed as a service. The workbook's
financial chain (loan table, income statement, working capital and free
cash flow) lives in `src/core/financiero/` and is checked against one fixed
run of the workbook: see `docs/methodology.md`.

---

## Architecture

```
src/
├── api/                  # FastAPI: REST endpoints, schemas, health
├── core/
│   ├── distributions/    # triangular, normal, uniform sampling
│   ├── valuation/        # DCF, WACC, Monte Carlo, escenarios
│   ├── financiero/       # Loan table, income statement, working capital, free cash flow
│   ├── canvas/           # Canvas model, questionnaire, country defaults, plan evaluation
│   └── macro/            # Country macro data loader
├── infrastructure/       # db, cache, payments (Stripe)
└── services/             # PDF report generation, email
data/
├── cases/                # Company scenarios: facts, assumptions, references
├── countries/            # Country defaults of the questionnaire, each value with its source
├── reference/            # Industry margins of listed companies (reference class)
├── sources/              # Registry of cited sources
└── macro/                # Country YAML snapshots (several placeholders)
tests/
├── unit/                 # Fast, isolated, no I/O
└── integration/          # End-to-end API + DB
landing/                  # Static HTML for valuationapp.co
docs/
├── methodology.md        # How the DCF is built, line by line
└── questionnaire.md      # From the canvas to the numbers
```

---

## Roadmap

- [x] Monte Carlo DCF with triangular distributions
- [x] WACC with country risk premium (CO, AR, US)
- [x] Macro data layer (YAML-backed, quarterly refresh)
- [x] REST API (FastAPI)
- [x] Business Model Canvas model (`src/core/canvas/`)
- [x] React UI for the canvas wizard (`frontend/`)
- [x] PDF report generator (legacy v0.2 layout, superseded)
- [x] Port of the workbook's loan table, income statement, working capital and free cash flow
- [x] Port of the workbook's questionnaire, and a recommended model with sourced country defaults
- [x] Connect the canvas wizard (`frontend/`) to `POST /api/v1/canvas/plan`
- [ ] Stripe / Lemon Squeezy payment integration
- [ ] Spanish + Portuguese localization

---

## Positioning

This engine is built for:

1. **Big 4 / tier-1 consultants** doing Latam valuation work — McKinsey
   QuantumBlack, BCG Gamma, PwC Valuations, Deloitte, EY-Parthenon, KPMG.
2. **Family offices and angel investors** evaluating PYMEs in CO/AR/MX.
3. **Latam founders** seeking a defensible valuation for fundraising,
   credit applications, or M&A.

If you are a recruitment partner at McKinsey, BCG, PwC, Deloitte, EY,
or KPMG and you found this repo because of its technical content — I
would welcome a conversation. My background: MSc Data Analytics (UNAL
2024), Specialization in Financial Engineering (UNAL 2017), 7 years
backend / AI engineering.

---

## Contributing

Issues and PRs welcome. Please open an issue before submitting large
changes — this engine has opinions about defaults.

## License

MIT — see [LICENSE](LICENSE).

## Credits

The nine-block canvas this project builds on is the Business Model Canvas,
created by Alexander Osterwalder and Yves Pigneur (*Business Model
Generation*, 2010) and published by [Strategyzer AG](https://www.strategyzer.com/) under
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). This project
extends it: each block asks for quantified inputs, and the engine adds an
annual projection, a Monte Carlo simulation, a sensitivity analysis and a
country cost of capital. The adapted board is a modified version of the
canvas and is shared under the same licence; the code is MIT. This project is
not affiliated with, sponsored by or endorsed by Strategyzer AG or the
authors. See [`THIRD_PARTY.md`](THIRD_PARTY.md).
