# Ecopetrol S.A.: year-end 2023 scenario

This is a worked scenario, not a forecast and not a validation against any
analyst. It is retrospective: it combines a share price of the end of 2023
with financial statements published afterwards. It replaces the Ecopetrol case
of release v0.2, whose share count, price unit, debt and revenue did not
reconcile with the company's filing (see [`docs/ERRATA.md`](../ERRATA.md)).

Every table below is written by `scripts/generate_docs.py` from the case file
and the engine. Facts, assumptions and model outputs are kept in separate
tables.

<!-- BEGIN GENERATED: summary -->
| | |
|---|---|
| Price date | 2023-12-29 |
| Information as of | 2024-04-18 (retrospective: figures published after the price date are used) |
| Currency and basis | USD, nominal |
| Share unit | ordinary share |
| Cost of equity path | A |
| Case file | [`data/cases/ecopetrol_fy2023.yaml`](../../data/cases/ecopetrol_fy2023.yaml) |
| Sources | [`data/sources/sources.yaml`](../../data/sources/sources.yaml) |
<!-- END GENERATED: summary -->

## Facts and their sources

Financial-statement figures come from the 2023 Form 20-F, which is reported in
Colombian pesos. Flow items are converted at the average official exchange
rate of the year and balance-sheet items at the year-end rate. The ordinary
share is priced against ordinary shares, so no ADR ratio enters the
calculation.

<!-- BEGIN GENERATED: facts -->
| Figure | As reported | In case units | Source | Locator |
|---|---:|---:|---|---|
| Exchange rate, 2023 average | 4,325.05 COP per USD |  | Tasa de Cambio Representativa del Mercado (TRM), histórico | mean of the TRM in force on each of the 365 calendar days of 2023 |
| Exchange rate, 2023-12-29 | 3,822.05 COP per USD |  | Tasa de Cambio Representativa del Mercado (TRM), histórico | TRM in force 2023-12-29 to 2023-12-31 |
| Revenue, base year | 143,189,602 COP millions | USD 33,107 M | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:Revenue, 2023-01-01..2023-12-31 |
| Debt | 105,815,527 COP millions | USD 27,686 M | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:Borrowings, 2023-12-31 |
| Cash and equivalents | 12,336,115 COP millions | USD 3,228 M | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:CashAndCashEquivalents, 2023-12-31 |
| Shares outstanding | 41,116.69 millions of ordinary shares |  | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | dei:EntityCommonStockSharesOutstanding, 2023-12-31 (41,116,694,690) |
| Non-controlling interests (book value) | 24,545,853 COP millions | USD 6,422 M | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:NoncontrollingInterests, 2023-12-31 |
| Share price | 2,340 COP per ordinary share | USD 0.612 per share | Daily closing prices (chart API) | ECOPETROL.CL, close of 2023-12-29 (Bolsa de Valores de Colombia) |
| Risk-free rate | 3.88% |  | Daily Treasury Par Yield Curve Rates | 10 Yr, 12/29/2023 |
| Unlevered beta | 0.876 |  | Betas by Sector, Global, January 2024 edition | Industry Averages, row 'Oil/Gas (Integrated)', column 'Unlevered beta' (0.876441, 36 firms) |
| Total equity risk premium | 7.38% |  | Country Default Spreads and Risk Premiums, January 2024 edition | ERPs by country, row 40 (Colombia, Baa2), column E 'Total Equity Risk Premium' |
| Sovereign default spread | 2.07% |  | Country Default Spreads and Risk Premiums, January 2024 edition | ERPs by country, row 40 (Colombia, Baa2), column D 'Rating-based Default Spread' |
| Operating profit, FY2023 | 41,758,981 COP millions |  | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:ProfitLossFromOperatingActivities, 2023 |
| Depreciation and amortisation, FY2023 | 13,812,387 COP millions |  | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:AdjustmentsForDepreciationAndAmortisationExpense, 2023 |
| Purchases of property, plant and equipment, FY2023 | 9,349,885 COP millions |  | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities, 2023 |
| Purchases of exploration and evaluation assets, FY2023 | 13,964,435 COP millions |  | Ecopetrol S.A., Form 20-F for fiscal year 2023 (XBRL company facts) | ifrs-full:PurchaseOfExplorationAndEvaluationAssets, 2023 |
| ADS price | 11.92 USD per ADS |  | Daily closing prices (chart API) | EC, close of 2023-12-29 (NYSE) |
| Shares per ADS | 20 ordinary shares per ADS |  | Ecopetrol S.A., Form 20-F for fiscal year 2021, copy published by the company | Cover page: American Depository Shares, each representing 20 common shares |
| UBS price target in force on the price date | 12 USD per ADS |  | UBS Research Disclosures, Ecopetrol: history of price targets | Price target set on 2023-08-25 (Neutral), in force until 2024-08-30 |
<!-- END GENERATED: facts -->

## Scenario assumptions

These are the author's parameters. They are not facts and they are not
outputs. The third column shows the level of the same item in the filing, for
comparison.

<!-- BEGIN GENERATED: assumptions -->
| Assumption | Value | FY2023 level from the filing | Note |
|---|---:|---|---|
| Revenue growth | 3% (per year, nominal USD) |  | Author's scenario parameter, kept from v0.2. |
| EBITDA margin | 33.6% (of revenue) | 38.8% (operating profit plus depreciation and amortisation) | Author's scenario parameter, kept from v0.2. |
| Depreciation and amortisation | 12% (of revenue) | 9.6% | Author's scenario parameter, kept from v0.2 (depreciation). |
| Capital expenditure | 5,500 USD millions per year | USD 5,391 M (property, plant and equipment plus exploration assets, at the average rate) | Author's scenario parameter, kept from v0.2 and held flat. |
| Working capital | 1% (of the change in revenue) |  | Author's scenario parameter, kept from v0.2. |
| Tax rate | 35% |  | Colombian statutory corporate rate used as the scenario rate; the oil surtax is not modelled. |
| Terminal growth | 2.5% (per year, nominal USD) |  | Author's scenario parameter, kept from v0.2. It is below the risk-free rate used. |
| Cost of debt | 5.95% | | Risk-free rate plus the sovereign default spread (both facts above). It prices the sovereign's credit risk, not the company's. |
<!-- END GENERATED: assumptions -->

## Engine output

Reproduce with:

```bash
python -c "
from src.core.valuation.cases import load_case, evaluate_case
r = evaluate_case(load_case('ecopetrol_fy2023'))
print(round(r.wacc.wacc_pct, 2), round(r.value_per_share, 3))"
```

<!-- BEGIN GENERATED: output -->
| Output | Value |
|---|---:|
| Market capitalisation | USD 25,173 M |
| Debt / (debt + equity), market values | 52.4% |
| Levered beta | 1.502 |
| Cost of equity (Path A: risk-free + beta x total ERP) | 14.97% |
| After-tax cost of debt | 3.87% |
| WACC, U.S. dollars | 9.15% |
| Free cash flow, years 1 to 5 (USD M) | 3,370; 3,636; 3,910; 4,192; 4,483 |
| Present value of explicit cash flows | USD 14,992 M |
| Present value of terminal value (`gordon_growth`) | USD 44,574 M |
| Enterprise value | USD 59,566 M |
| Net debt | USD 24,458 M |
| Equity value before minorities | USD 35,108 M |
| Non-controlling interests (book value) | USD 6,422 M |
| Equity value to shareholders | USD 28,686 M |
| **Value per share (model output)** | **USD 0.698** |
| **Value per ADS (20 x value per share)** | **USD 13.95** |
| Terminal value as a share of enterprise value | 74.8% |
<!-- END GENERATED: output -->

<!-- BEGIN GENERATED: notes -->
- One ADS is 20 ordinary shares, so the output is USD 13.95 per ADS, against an ADS close of USD 11.92 on the price date. The two prices and the exchange rate imply 19.5 shares per ADS.
- Minority interests are deducted at book value: USD 0.156 per share. Their fair value has not been estimated.
- The terminal growth rate (2.5%) is below the risk-free rate (3.88%).
- For comparison, the market price per share on the price date was USD 0.612. That is a fact from the table of facts, not an output of the model.
<!-- END GENERATED: notes -->

## Sensitivity to the margin assumptions

<!-- BEGIN GENERATED: sensitivity -->
| EBITDA margin | D&A | Value per ordinary share |
|---:|---:|---:|
| 33.6% (scenario) | 12% | USD 0.698 |
| 38.8% (FY2023 level) | 9.6% | USD 1.020 |
<!-- END GENERATED: sensitivity -->

## Limitations

- **Minority interests at book value.** The cash flows are consolidated, so
  the claim of minority shareholders of subsidiaries is subtracted at book
  value, which is an approximation.
- **Constant capital structure and discount rate.** The WACC uses the market
  debt ratio of the price date for every year.
- **Cost of debt is sovereign, not corporate.**
- **Commodity prices are not modelled.** Revenue grows at a flat rate.
- **Share price from a data vendor**, not from an official exchange record.

## Unverified third-party figures

Release v0.2 compared its output with the figures below. No primary document
has been located for them. They are carried in the case file as
`unverified_reference`, cannot enter a calculation and are not used as
evidence of anything.

<!-- BEGIN GENERATED: references -->
| Figure quoted in release v0.2 | Value | Model output in the same unit | Why it is unverified |
|---|---:|---:|---|
| Sell-side target price | 15 USD per ADS (unit inferred) | USD 13.95 per ADS (-7.0%) | Attributed in v0.2 to 'Bancolombia Equity Research, Dec 2023'. Neither the report nor any public mention of a USD 15.00 target by Bancolombia was found; Bancolombia's public targets for Ecopetrol are in COP per ordinary share (for example COP 3,490 in April 2022, La República). The unit is inferred: per ordinary share, USD 15.00 would be 25 times the market price of USD 0.61, so if the figure is genuine it is per ADS, or a COP target converted to one. |
| Sell-side WACC | 12.5% |  | Attributed in v0.2 to the same report. The components listed with it in v0.2 (Ke 11.5%, Kd 11.0%, tax 35%, D/V 25%) give 10.41%, not 12.5%. |

These figures are not used in any calculation and are not evidence of accuracy: the reports behind them have not been located. The column in the middle only puts the model's output in the same unit.
<!-- END GENERATED: references -->
