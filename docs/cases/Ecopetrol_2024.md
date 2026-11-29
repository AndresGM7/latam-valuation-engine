# Ecopetrol S.A.: year-end 2023 scenario

This is a worked scenario, not a forecast and not a validation against any
analyst. It replaces the Ecopetrol case of release v0.2, whose share count,
price unit, debt and revenue did not reconcile with the company's filing (see
[`docs/ERRATA.md`](../ERRATA.md)).

| | |
|---|---|
| Price date | 2023-12-29 |
| Information as of | 2024-04-18 (retrospective: the FY2023 statements and the January 2024 discount-rate data were published after the price date) |
| Currency and basis | U.S. dollars, nominal |
| Share unit | Ordinary share (41,116,694,690 outstanding) |
| Case file | [`data/cases/ecopetrol_fy2023.yaml`](../../data/cases/ecopetrol_fy2023.yaml) |
| Sources | [`data/sources/sources.yaml`](../../data/sources/sources.yaml) |

## Facts and their sources

All financial-statement figures come from the 2023 Form 20-F (XBRL data, SEC
accession 0001410578-24-000515), reported in Colombian pesos.

| Input | Reported | Converted | Source and locator |
|---|---:|---:|---|
| Revenue, FY2023 | COP 143,189,602 M | USD 33,107 M | `ifrs-full:Revenue`; average 2023 exchange rate |
| Borrowings, 2023-12-31 | COP 105,815,527 M | USD 27,686 M | `ifrs-full:Borrowings`; year-end exchange rate |
| Cash, 2023-12-31 | COP 12,336,115 M | USD 3,228 M | `ifrs-full:CashAndCashEquivalents`; year-end exchange rate |
| Non-controlling interests, 2023-12-31 | COP 24,545,853 M | USD 6,422 M | `ifrs-full:NoncontrollingInterests` (book value); year-end exchange rate |
| Ordinary shares | 41,116,694,690 | | `dei:EntityCommonStockSharesOutstanding` |
| Share price, 2023-12-29 | COP 2,340 | USD 0.612 | Close on the Colombian exchange (vendor data: Yahoo Finance) |
| Exchange rate, 2023 average | 4,325.05 COP/USD | | Official rate (TRM), mean of the 365 daily values |
| Exchange rate, 2023-12-29 | 3,822.05 COP/USD | | Official rate (TRM) |
| Risk-free rate | 3.88% | | U.S. Treasury 10-year par yield, 2023-12-29 |
| Unlevered beta | 0.876 | | Damodaran, global betas, January 2024, Oil/Gas (Integrated) |
| Total equity risk premium, Colombia | 7.38% | | Damodaran, country risk, January 2024, row 40, column E |
| Sovereign default spread, Colombia | 2.07% | | Same file, column D |

The ordinary share is priced against ordinary shares, so no ADR ratio enters
the calculation.

## Scenario assumptions

These are the author's parameters, kept from release v0.2. They are not facts.

| Assumption | Value | For reference, FY2023 reported |
|---|---:|---|
| Revenue growth | 3.0% a year | |
| EBITDA margin | 33.6% | Operating profit plus depreciation and amortisation: 38.8% of revenue |
| Depreciation and amortisation | 12.0% of revenue | 9.6% |
| Capital expenditure | USD 5,500 M a year, flat | About USD 5,391 M (property, plant and equipment plus exploration assets) |
| Working capital | 1.0% of the change in revenue | |
| Tax rate | 35% | Statutory rate; the oil surtax is not modelled |
| Terminal growth | 2.5% | Below the 3.88% risk-free rate |
| Cost of debt | Risk-free rate + sovereign default spread = 5.95% | Prices the sovereign's credit risk, not the company's |

## Engine output

Reproduce with:

```bash
python -c "
from src.core.valuation.cases import load_case, evaluate_case
r = evaluate_case(load_case('ecopetrol_fy2023'))
print(round(r.wacc.wacc_pct, 2), round(r.value_per_share, 3))"   # 9.15 0.698
```

| Output | Value |
|---|---:|
| Market capitalisation | USD 25,173 M |
| Debt / (debt + equity), market values | 52.4% |
| Levered beta | 1.502 |
| Cost of equity (Path A: risk-free + beta x total ERP) | 14.97% |
| After-tax cost of debt | 3.87% |
| WACC | 9.15% |
| Free cash flow, years 1 to 5 (USD M) | 3,370; 3,636; 3,910; 4,192; 4,483 |
| Present value of explicit cash flows | USD 14,992 M |
| Present value of terminal value (Gordon growth) | USD 44,574 M |
| Enterprise value | USD 59,566 M |
| Net debt | USD 24,458 M |
| Equity value before minorities | USD 35,108 M |
| Non-controlling interests (book value) | USD 6,422 M |
| Equity value to shareholders | USD 28,686 M |
| **Value per ordinary share** | **USD 0.698** |
| Market price per ordinary share, 2023-12-29 | USD 0.612 |
| Terminal value as a share of enterprise value | 74.8% |

For readers used to the New York listing: at 20 ordinary shares per ADS the
output is about USD 13.95 per ADS, against an ADS close of USD 11.92 on the
same day. The ratio of 20 is marked as pending in the case file because the
2023 cover page could not be opened; the two prices and the exchange rate
imply 19.5.

## Sensitivity to the margin assumptions

| EBITDA margin | D&A | Value per ordinary share |
|---:|---:|---:|
| 33.6% (scenario) | 12.0% | USD 0.698 |
| 38.8% (FY2023 level) | 9.6% | USD 1.020 |

## Limitations

- **Minority interests are deducted at book value.** The cash flows are
  consolidated, so the claim of minority shareholders of subsidiaries is
  subtracted (USD 0.156 per share). Book value is an approximation; their
  fair value has not been estimated.
- **Constant capital structure and discount rate.** The WACC uses the market
  debt ratio of the price date for every year.
- **Cost of debt is sovereign, not corporate.**
- **Commodity prices are not modelled.** Revenue grows at a flat rate.
- **Share price from a data vendor**, not from an official exchange record.

## Unverified third-party figures

Release v0.2 compared its output with a target price of USD 15.00 and a WACC
of 12.5%, attributed to "Bancolombia Equity Research, Dec 2023". The report has
not been located, the unit of that target is unknown, and the components listed
with that WACC give 10.41%. Those figures are carried in the case file as
`unverified_reference` and are not used as evidence of anything.
