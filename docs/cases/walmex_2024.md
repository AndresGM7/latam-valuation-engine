# Wal-Mart de México (WALMEX): year-end 2023 scenario

This is a worked scenario, not a forecast and not a validation against any
analyst. It is the third case of the project, next to
[Ecopetrol](Ecopetrol_2024.md) (Colombia, oil and gas) and
[YPF](YPF_2024.md) (Argentina, oil and gas), and it differs from them in
sector (retail) and in currency treatment (cash flows stay in pesos).

It replaces the version published with release v0.2. Changes are listed at the
end and in [`docs/ERRATA.md`](../ERRATA.md).

| | |
|---|---|
| Price date | 2023-12-29 |
| Information as of | 2024-04-29 (retrospective: the FY2023 statements and the January 2024 discount-rate data were published after the price date) |
| Currency and basis | Mexican pesos, nominal |
| Share unit | Ordinary share (17,446,322,177 outstanding) |
| Case file | [`data/cases/walmex_fy2023.yaml`](../../data/cases/walmex_fy2023.yaml) |
| Sources | [`data/sources/sources.yaml`](../../data/sources/sources.yaml) |

## Facts and their sources

Company figures come from the 2023 annual report filed with the Mexican stock
exchange
(`https://files.walmex.mx/upload/files/2023/ES/Anual/Walmex_Reporte_Anual_BMV_2023.pdf`,
335 pages; page numbers are PDF page indices).

| Input | Value | Page |
|---|---:|---|
| Revenue, FY2023 | MXN 886,523 M | p. 9, p. 152 |
| EBITDA, FY2023 | MXN 93,853 M | p. 9 |
| Depreciation and amortisation, FY2023 | MXN 20,577 M | p. 152 |
| Purchases of property and equipment, FY2023 | MXN 28,792 M | p. 152 |
| Net income, FY2023 | MXN 51,590 M | p. 9 |
| Cash and equivalents, 2023-12-31 | MXN 40,669 M | p. 224 |
| Lease liabilities, 2023-12-31 | MXN 75,254 M | p. 224 (short term), p. 249 note 16 (long term) |
| Shares outstanding | 17,446,322,177 | p. 3 |
| Share price, 2023-12-29 | MXN 71.39 | Close on the Mexican exchange (vendor data: Yahoo Finance) |

Discount-rate inputs, all in U.S. dollars:

| Input | Value | Source |
|---|---:|---|
| Risk-free rate | 3.88% | U.S. Treasury 10-year par yield, 2023-12-29 |
| Unlevered beta | 0.943 | Damodaran, global betas, January 2024, Retail (General) |
| Total equity risk premium, Mexico (Baa2) | 7.38% | Damodaran, country risk, January 2024, row 101, column E |
| Sovereign default spread, Mexico | 2.07% | Same file, column D |

## Scenario assumptions

These are the author's parameters. They are not facts.

| Assumption | Value | Note |
|---|---:|---|
| Revenue growth | 7.0% a year, nominal pesos | Kept from release v0.2 |
| EBITDA margin | 10.59% | Held at the FY2023 level |
| Depreciation and amortisation | 2.32% of revenue | Held at the FY2023 level |
| Capital expenditure | MXN 28,792 M a year, flat | Held at the FY2023 level |
| Working capital | 1.0% of the change in revenue | Kept from release v0.2 |
| Tax rate | 30% | Statutory rate |
| Terminal growth | 3.5%, nominal pesos | Below the peso equivalent of the risk-free rate (4.9%) |
| Expected inflation, United States | 2.0% | Set equal to the Federal Reserve's goal |
| Expected inflation, Mexico | 3.0% | Set equal to Banco de México's target |

## Currency treatment

The cost of capital is built in dollars and the cash flows are in pesos, so the
rate is restated with the inflation differential:

```
rate_MXN = (1 + rate_USD) x (1 + inflation_MXN) / (1 + inflation_USD) - 1
         = 1.1074 x 1.03 / 1.02 - 1 = 11.82%
```

## Engine output

| Output | Value |
|---|---:|
| Market capitalisation | MXN 1,245,493 M |
| Debt / (debt + equity), market values | 5.7% |
| Levered beta | 0.983 |
| Cost of equity (Path A), dollars | 11.13% |
| WACC, dollars | 10.74% |
| Discount rate, pesos | 11.82% |
| Free cash flow, years 1 to 5 (MXN M) | 47,508; 52,849; 58,564; 64,678; 71,221 |
| Present value of explicit cash flows | MXN 208,735 M |
| Present value of terminal value (Gordon growth) | MXN 506,603 M |
| Enterprise value | MXN 715,337 M |
| Net debt (lease liabilities less cash) | MXN 34,585 M |
| Equity value | MXN 680,752 M |
| **Value per share** | **MXN 39.02** |
| Market price per share, 2023-12-29 | MXN 71.39 |
| Terminal value as a share of enterprise value | 70.8% |

## Sensitivity to revenue growth

| Revenue growth | Value per share |
|---:|---:|
| 3% | MXN 30.31 |
| 5% | MXN 34.52 |
| 7% (scenario) | MXN 39.02 |
| 9% | MXN 43.84 |
| 12% | MXN 51.70 |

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

Release v0.2 compared its output with "Banorte 78.00" and "GBM 75.00" targets
and a "typical" sell-side WACC of 11.5%, which that release itself described as
estimates not taken from published reports. No report has been located. They
are carried in the case file as `unverified_reference` and are not used as
evidence of anything.

## Changes from the v0.2 version of this document

- The discount rate used January 2026 premiums for a 2023 valuation, with
  Mexico values (6.10% and 1.84%) that did not match that edition. It now uses
  the January 2024 edition.
- A dollar discount rate (10.18%) was applied to peso cash flows. The rate is
  now restated in pesos.
- Net debt was set to zero and the debt ratio to an assumed 15%. Both now come
  from the balance sheet and the market capitalisation.
- The cross-country table (including a United States column with no stated
  beta or capital structure) and the "match" and "conservative" verdicts were
  removed.
