# Wal-Mart de México (WALMEX): year-end 2023 scenario

This is a worked scenario, not a forecast and not a validation against any
analyst. It is retrospective: it combines a share price of the end of 2023
with an annual report published afterwards. It is the third case of the
project, next to [Ecopetrol](Ecopetrol_2024.md) (Colombia, oil and gas) and
[YPF](YPF_2024.md) (Argentina, oil and gas), and it differs from them in sector
(retail) and in currency treatment (cash flows stay in pesos).

It replaces the version published with release v0.2. Changes are listed at the
end and in [`docs/ERRATA.md`](../ERRATA.md).

Every table below is written by `scripts/generate_docs.py` from the case file
and the engine. Facts, assumptions and model outputs are kept in separate
tables.

<!-- BEGIN GENERATED: summary -->
| | |
|---|---|
| Price date | 2023-12-29 |
| Information as of | 2024-04-29 (retrospective: figures published after the price date are used) |
| Currency and basis | MXN, nominal |
| Share unit | ordinary share |
| Cost of equity path | A |
| Case file | [`data/cases/walmex_fy2023.yaml`](../../data/cases/walmex_fy2023.yaml) |
| Sources | [`data/sources/sources.yaml`](../../data/sources/sources.yaml) |
<!-- END GENERATED: summary -->

## Facts and their sources

Company figures come from the 2023 annual report filed with the Mexican stock
exchange (335 pages; page numbers are PDF page indices). The discount-rate
inputs are in U.S. dollars.

<!-- BEGIN GENERATED: facts -->
| Figure | As reported | In case units | Source | Locator |
|---|---:|---:|---|---|
| Revenue, base year | 886,523 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 9, 'Total ingresos'; p. 152, 'Ingresos' (886,523,205 thousand) |
| Debt | 75,253.80 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 224, short-term lease liabilities (4,312,123 thousand) + p. 249 note 16, long-term lease liabilities (70,941,673 thousand) |
| Cash and equivalents | 40,668.99 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 224, 'Efectivo y equivalentes de efectivo' (40,668,985 thousand) |
| Shares outstanding | 17,446.32 millions of ordinary shares |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 3, 'Número de acciones' (17,446,322,177) |
| Share price | 71.39 MXN per ordinary share |  | Daily closing prices (chart API) | WALMEX.MX, close of 2023-12-29 (Bolsa Mexicana de Valores) |
| Risk-free rate | 3.88% (USD) |  | Daily Treasury Par Yield Curve Rates | 10 Yr, 12/29/2023 |
| Unlevered beta | 0.943 |  | Betas by Sector, Global, January 2024 edition | Industry Averages, row 'Retail (General)', column 'Unlevered beta' (0.943270, 256 firms) |
| Total equity risk premium | 7.38% |  | Country Default Spreads and Risk Premiums, January 2024 edition | ERPs by country, row 101 (Mexico, Baa2), column E 'Total Equity Risk Premium' |
| Sovereign default spread | 2.07% |  | Country Default Spreads and Risk Premiums, January 2024 edition | ERPs by country, row 101 (Mexico, Baa2), column D 'Rating-based Default Spread' |
| EBITDA, FY2023 | 93,853 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 9, 'Flujo operativo (EBITDA)' |
| Depreciation and amortisation, FY2023 | 20,577.44 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 152, 'Depreciación y amortización operativa' (20,577,439 thousand) |
| Net income, FY2023 | 51,590 MXN millions |  | Wal-Mart de México S.A.B. de C.V., Reporte Anual 2023 (BMV) | p. 9, 'Utilidad neta (Participación controladora)' |
<!-- END GENERATED: facts -->

## Scenario assumptions

These are the author's parameters. They are not facts and they are not
outputs. The third column shows the level of the same item in the annual
report, for comparison.

<!-- BEGIN GENERATED: assumptions -->
| Assumption | Value | FY2023 level from the filing | Note |
|---|---:|---|---|
| Revenue growth | 7% (per year, nominal MXN) |  | Author's scenario parameter, kept from v0.2. |
| EBITDA margin | 10.59% (of revenue) | 10.59% | Held at the FY2023 level (EBITDA over revenue, annual report p. 9). |
| Depreciation and amortisation | 2.32% (of revenue) | 2.32% | Held at the FY2023 level (depreciation and amortisation over revenue, annual report p. 152). |
| Capital expenditure | 28,792 MXN millions per year |  | Held flat at the FY2023 level (annual report, p. 152, 'Adquisición de propiedades y equipo'). |
| Working capital | 1% (of the change in revenue) |  | Author's scenario parameter, kept from v0.2. |
| Tax rate | 30% |  | Mexican statutory corporate rate used as the scenario rate. |
| Terminal growth | 3.5% (per year, nominal MXN) |  | Author's scenario parameter, kept from v0.2. |
| Expected inflation, currency of the rate | 2% (per year, USD) |  | Long-run expected U.S. inflation set equal to the Federal Reserve's 2% goal. |
| Expected inflation, currency of the cash flows | 3% (per year, MXN) |  | Long-run expected Mexican inflation set equal to Banco de México's 3% target. |
| Cost of debt | 5.95% | | Risk-free rate plus the sovereign default spread (both facts above). It prices the sovereign's credit risk, not the company's. |
<!-- END GENERATED: assumptions -->

## Currency treatment

The cost of capital is built in dollars and the cash flows are in pesos, so the
rate is restated with the inflation differential:

<!-- BEGIN GENERATED: notes -->
```
rate_MXN = (1 + rate_USD) x (1 + inflation_MXN) / (1 + inflation_USD) - 1
         = 1.1074 x 1.03 / 1.02 - 1 = 11.82%
```

- The terminal growth rate (3.5%) is below the peso equivalent of the risk-free rate (4.9%).
- Net debt is lease liabilities less cash: MXN 34,585 M.
- For comparison, the market price per share on the price date was MXN 71.39. That is a fact from the table of facts, not an output of the model.
<!-- END GENERATED: notes -->

## Engine output

<!-- BEGIN GENERATED: output -->
| Output | Value |
|---|---:|
| Market capitalisation | MXN 1,245,493 M |
| Debt / (debt + equity), market values | 5.7% |
| Levered beta | 0.983 |
| Cost of equity (Path A: risk-free + beta x total ERP) | 11.13% |
| After-tax cost of debt | 4.16% |
| WACC, U.S. dollars | 10.74% |
| Discount rate restated in MXN | 11.82% |
| Free cash flow, years 1 to 5 (MXN M) | 47,508; 52,849; 58,564; 64,678; 71,221 |
| Present value of explicit cash flows | MXN 208,735 M |
| Present value of terminal value (`gordon_growth`) | MXN 506,603 M |
| Enterprise value | MXN 715,337 M |
| Net debt | MXN 34,585 M |
| Equity value to shareholders | MXN 680,752 M |
| **Value per share (model output)** | **MXN 39.02** |
| Terminal value as a share of enterprise value | 70.8% |
<!-- END GENERATED: output -->

## Sensitivity to revenue growth

<!-- BEGIN GENERATED: sensitivity -->
| Revenue growth | Value per share |
|---:|---:|
| 3% | MXN 30.31 |
| 5% | MXN 34.52 |
| 7% (scenario) | MXN 39.02 |
| 9% | MXN 43.84 |
| 12% | MXN 51.70 |
<!-- END GENERATED: sensitivity -->

The scenario value is below the market price across this range. No cause is
claimed for that gap: the scenario holds the margin and capital expenditure at
their FY2023 levels and uses a single growth rate, and none of those choices
has been tested against the company's history.

## Limitations

- **Leases.** EBITDA excludes rent under IFRS 16, so lease liabilities are
  treated as debt. The long-term figure comes from note 16; the short-term one
  from the balance sheet.
- **Inflation expectations are central-bank targets**, not market forecasts
  dated at the price date.
- **Cost of debt is sovereign, not corporate.**
- **Share price from a data vendor**, not from an official exchange record.

## Unverified third-party figures

Release v0.2 compared its output with the figures below, which that release
itself described as estimates not taken from published reports. No report has
been located. They are carried in the case file as `unverified_reference`,
cannot enter a calculation and are not used as evidence of anything.

<!-- BEGIN GENERATED: references -->
| Figure quoted in release v0.2 | Value | Model output in the same unit | Why it is unverified |
|---|---:|---:|---|
| Sell-side target price, average | 76.50 MXN per share | MXN 39.02 per share (-49.0%) | Average of two figures described in v0.2 as 'Banorte 78.00' and 'GBM 75.00', 'estimated from consensus reports' for 2024-Q1. No report has been located. |
| Sell-side WACC | 11.5% |  | Described in v0.2 as the 'typical sell-side WACC for MX retail'. No source. |

These figures are not used in any calculation and are not evidence of accuracy: the reports behind them have not been located. The column in the middle only puts the model's output in the same unit.
<!-- END GENERATED: references -->

## Changes from the v0.2 version of this document

- The discount rate used January 2026 premiums for a 2023 valuation, with
  Mexico values that did not match that edition. It now uses the January 2024
  edition.
- A dollar discount rate was applied to peso cash flows. The rate is now
  restated in pesos.
- Net debt was set to zero and the debt ratio to an assumed 15%. Both now come
  from the balance sheet and the market capitalisation.
- The cross-country table (including a United States column with no stated
  beta or capital structure) and the "match" and "conservative" verdicts were
  removed.
