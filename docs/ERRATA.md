# Errata

This file lists published statements of this project that are not supported by
evidence, with their correction. Historical artifacts are kept unchanged so
they remain identifiable.

## Report v0.2 (`reports/latam_valuation_report_v0.2.pdf`)

- File: `reports/latam_valuation_report_v0.2.pdf`, released with tag `v0.2.0`
  (commit `651289e`), SHA-256
  `60c32fb08534734f9cc1febed0d48d1a0f068cb4a76d409b00f3cdbb3fb81d8e`.
- Status: **superseded**. The file is kept as published. It can be reproduced
  with `python examples/generate_report.py`, which now prints a notice on the
  cover and writes to a different file name.
- Replacement: the sourced scenarios in `data/cases/`, documented in
  `docs/cases/`. A corrected report has not been issued.

### Title and framing

| Statement in the report | Correction |
|---|---|
| "Validating Latam DCF against Sell-Side", "a reproducible validation ... against published equity research" | The sell-side figures were never located in a primary document. Comparing a model output with an unverified figure is not a validation. The report is a comparison between scenarios at most. |
| "Data as of: FY2023 audited financials; Damodaran Jan-2026" | The dates are mixed: FY2023 statements, discount-rate data of January 2026, an EMBI reading of November 2026 and analyst figures attributed to December 2023 and Q1 2024. The current cases are retrospective scenarios: a share price of 2023-12-29, the FY2023 statements (published in April 2024) and the January 2024 editions of the discount-rate data. |
| "Every input in this report is a public observable" | Several inputs do not match their stated source (see below) and the sell-side figures are unverified. |
| "We deliberately do not tune WACC, terminal growth, or capex", "with no tuning" | The projection parameters are the author's choices and several differ from the reported figures of the year. They are assumptions, now labelled as such in the case files. |

### Ecopetrol

| Statement in the report | Correction |
|---|---|
| Shares outstanding: 4,134 million | The 2023 Form 20-F reports 41,116,694,690 ordinary shares. 4,134 million is neither that figure nor its equivalent in ADSs. |
| Share price USD 12.50; target "per share" in USD | USD 12.50 is close to the price of one ADS in December 2023 (12.80 on 2023-12-15, 11.92 on 2023-12-29), not of one ordinary share. Shares and price were in different units. |
| Total debt USD 16,800 million; cash USD 3,800 million; revenue USD 39,371 million | The 20-F reports borrowings of COP 105,815,527 million, cash of COP 12,336,115 million and revenue of COP 143,189,602 million. The three dollar figures imply three different exchange rates (6,299, 3,246 and 3,637 pesos per dollar), so they cannot all be conversions of the filing. |
| Unlevered beta 0.764 ("Damodaran Oil/Gas Integrated", Jan 2026) | The January 2026 global file gives 0.593 for that industry (0.876 in the January 2024 file). |
| "Our DCF target ($14.04) is within 6.4% of the sell-side target ($15.00), a tight match", "an honest validation: our open-source pipeline reproduces a tier-1 sell-side target" | The USD 15.00 target and the 12.5% WACC attributed to "Bancolombia, Dec 2023" have not been located. The components listed with that WACC give 10.41%, not 12.5%. With the inputs above corrected and minority interests deducted, the scenario gives USD 0.70 per ordinary share (see `docs/cases/Ecopetrol_2024.md`). No statement about closeness to an analyst is supported. |

### YPF

| Statement in the report | Correction |
|---|---|
| Revenue USD 18,000 million; debt 7,900; cash 800; capex 5,000; price USD 22.50 | The 2023 Form 20-F reports revenue 17,311, borrowings 8,190, cash 1,123 and purchases of fixed and intangible assets 5,673 (USD millions). The ADS closed at 17.19 on 2023-12-29. |
| Country risk premium 10.9% "EMBI / BCRD sovereign spread" | That is an EMBI reading of November 2026 applied to a 2023 valuation. |
| FX risk premium of 10 points; Path B "required for hyperinflationary economies" | The premium has no source. Cash flows and rates are both in U.S. dollars, so adding a currency premium to the discount rate double-counts. |
| "the company holds ~1.5B barrels of in-ground reserves worth USD 30-40B", "reserves ... for YPF exceeds USD 30B" | No source is given for either figure. |
| "Our DCF-only output is therefore correctly conservative", "the gap ... is not a model error; it is the reserves premium that the market pays" | Not demonstrated. The negative value follows from the scenario's assumptions: with capital expenditure of USD 4,000 million instead of 5,000 the same scenario is positive (see `docs/cases/YPF_2024.md`). The gap to the market price has not been attributed to any cause. |
| Sell-side target USD 35.00 and WACC 27.8% ("Balanz / Goldman / Comafi (avg)"); "uses Merval-specific beta" | No report has been located. |

### Other inputs

| Statement in the report | Correction |
|---|---|
| "Colombia cost of debt: Tasa Bancos promedio from Superintendencia Financiera" | A peso lending rate was combined with a dollar cost of equity. The defaults now use a dollar cost of debt (risk-free rate plus the sovereign default spread). |
| Risk-free rate 4.30% | No dated source. The U.S. Treasury 10-year par yield was 3.88% on 2023-12-29 and 4.18% on 2025-12-31. |

## Documentation of release v0.2.0

| Where | Statement | Correction |
|---|---|---|
| `README.md`, `landing/index.html`, `docs/methodology.md` | SaaS tools "overvalue Colombian and Argentine SMEs by 30-60%"; the country risk premium "accounts for 30-60% of valuation differences" | No calculation or data in the repository supports the range. Removed. |
| `README.md` | "The Python port is 10,000x faster than the VBA loop" | The VBA loop was never benchmarked. Removed. |
| `README.md`, `landing/index.html`, `docs/methodology.md` | "100,000 iterations in ~120 ms" | The v0.2.0 code measured about 11 ms on an Apple M2 with Python 3.12.9 and NumPy 2.5.5. The current function also solves an internal rate of return per sample and measures about 67 ms (`scripts/benchmark_monte_carlo.py`). The figure is machine-dependent. |
| `README.md`, `landing/index.html`, API description | A claim of being unique among open-source tools in handling EMBI sovereign risk | The EMBI series does not enter the default WACC, and other open projects use country risk premiums. Removed. |
| `README.md`, `landing/index.html` | "Free API tier for up to 100 valuations / month"; `pip install latam-valuation-engine`; `docker pull andresgm7/latam-valuation-engine`; a `curl` to `api.latam-valuation.app`; "Defensible in front of any committee" | There is no hosted service, the package is not on PyPI and the image is not on Docker Hub (checked 2026-11-29). The examples now build and run locally. |
| `docs/cases/walmex_2024.md` | Cross-country table with a United States WACC of 9.70% | No beta or capital structure was stated for that column. Removed. |
| `CHANGELOG.md`, entry 0.2.0 | "WACC delta 0.33pp; DCF target within 7% of sell-side"; "67 passing" | The entry is kept as written. The measured gap to the unverified 12.5% figure was 2.48 points, and the suite at that commit had 99 tests, 9 of which failed for a missing dependency. |
| `src/core/valuation/wacc.py` | Defaults for Mexico, Chile, Brazil, Peru and the United States described as "Damodaran Jan 2026" | Those five entries did not match the January 2026 edition (nor July 2025, April 2026 or July 2026). All seven countries now quote that edition, with row references. |
| `src/core/valuation/industry_betas.py` | "Damodaran Jan 2026 betas" | 16 of 60 industries did not match the January 2026 global file and one industry is not in it. The table now matches the file for 59 industries. |

## Inventory of the 35 documentation figures that disagreed with the code at v0.2.0

Each figure below was quoted in a document of release `v0.2.0` and differed
from what the code of that same commit computed. "Generated" means the figure
is now written by `scripts/generate_docs.py` and checked by the test suite, so
it cannot drift again.

| # | Document | Figure at v0.2.0 (documented vs computed then) | Resolution |
|---|---|---|---|
| 1-6 | `README.md` | Colombia WACC 14.3 vs 14.01, delta 3.6 vs 3.27, Ke 15.5 vs 15.16; Argentina WACC 26.3 vs 26.76, delta 15.6 vs 16.02, Ke 25.1 vs 25.69 | Generated (`default-wacc-table`). The values also changed because the defaults were corrected. |
| 7, 13, 27 | `README.md`, `docs/methodology.md`, `landing/index.html` | Monte Carlo "~120 ms" vs about 11 ms measured | Replaced by the measured figure with its method and environment. Not generated: it depends on the machine. |
| 8 | `README.md` | Quickstart literal `wacc_pct=14.27` vs 14.01 | Generated (`quickstart`). |
| 9-12 | `docs/methodology.md` | ERP 5.50 and 8.00 vs 7.08 and 13.94; CRP 2.80 and 8.50 vs 2.85 and 9.71 | Generated (`defaults-table`). |
| 14-21 | `landing/index.html` | Colombia and Argentina Ke, WACC and their deltas (eight figures) | Generated (`wacc-rows`, `python-sample`, `country-loop`). |
| 22-26 | `landing/index.html` | Monte Carlo sample: mean 36.71 vs 77.93, P(VPN>0) 92.8% vs 99.9%, p05 -8.4 vs 32.2, p50 28.2 vs 76.4, p95 74.1 vs 129.1 | Generated (`sample-output`, `api-response`). |
| 28-30 | `CHANGELOG.md`, entry 0.2.0 | "WACC delta 0.33pp" vs 2.48; "67 passing" vs 90 of 99; "18 countries" vs 17 | Historical entry kept as written; corrected here. |
| 31 | `docs/cases/walmex_2024.md` | Target 51.43 vs 51.45 | The document was rebuilt; its figures are generated. |
| 32-34 | `docs/cases/walmex_2024.md` | Cross-country WACC 12.74, 24.26 and 11.19 vs 10.02, 21.28 and 10.18 | Table removed. |
| 35 | `tests/integration/test_ecopetrol_vs_sellside.py` | Docstring "within 1pp", assertion 3pp, measured gap 2.48 | The comparison against an unverified figure was removed. |

