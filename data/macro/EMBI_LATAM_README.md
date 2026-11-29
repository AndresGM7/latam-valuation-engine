# EMBI spreads (Latin America): metadata only

The EMBI (Emerging Markets Bond Index) is a family of J.P. Morgan indices of
emerging-market sovereign bonds. Its spread is the yield difference against
U.S. Treasury bonds.

**The data file is not distributed with this repository.** Releases up to
`v0.2.0` bundled `EMBI_Latam_BCRD.xlsx`. It was removed because no
redistribution permission is documented:

- J.P. Morgan index material states: "This Material or any portion hereof may
  not be reprinted, sold or redistributed without the written consent of
  J.P. Morgan." (<https://www.jpmorgan.com/markets/index-research/composition-docs>,
  read 2026-11-29).
- The site of the republishing central bank is marked "Todos los derechos
  reservados" (read 2026-11-29). An earlier version of this file described the
  data as public domain; no source for that statement was found.

## Dataset description

| Field | Value |
|-------|-------|
| Index owner | J.P. Morgan |
| Republisher | Banco Central de la República Dominicana (BCRD) |
| Page | <https://www.bancentral.gov.do/a/d/2585-entorno-internacional> |
| File (as of 2026-11-29) | <https://cdn.bancentral.gov.do/documents/entorno-internacional/documents/Serie_Historica_Spread_del_EMBI.xlsx> |
| Expected file | Excel workbook with a sheet named `Serie Histórica`; the header is on the second row; one `Fecha` column and one column per country |
| Unit | Percentage points (for example, `2.61` means 261 basis points) |
| Frequency | Daily (business days) |
| Coverage of the copy used during development | 2007-10-29 to 2026-11-24 |

## How to use your own copy

1. Download the workbook from the page above, subject to its terms of use.
2. Save it outside version control, or at `data/macro/EMBI_Latam_BCRD.xlsx`
   (that path is git-ignored).
3. If you saved it elsewhere, set `EMBI_DATASET_PATH` to its location.

Without the file, `load_embi()` raises `FileNotFoundError` with these
instructions and the EMBI endpoints answer `503` with a generic message (the
server path is written to the log, not sent to the client).

## How the engine uses it

The EMBI series does **not** enter the default WACC. `wacc_from_defaults`
reads only the Damodaran premiums in `src/core/valuation/wacc.py`. An EMBI
spread reaches the cost of equity only when a caller passes it explicitly as
`country_risk_premium_pct` to `wacc_decomposable`.
