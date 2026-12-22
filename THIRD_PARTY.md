# Third-party material and data

The code in this repository is MIT-licensed (see `LICENSE`). The MIT licence
covers the code only. This file lists every piece of third-party material or
data the project uses or used, who owns it, what evidence of permission was
found, and whether it is redistributed here.

Evidence was collected on 2026-11-29 and 2026-11-30. "Not verified" means no licence text
could be located; it does not mean the material is free to reuse.

## Redistributed in this repository

| Item | Owner | Licence / evidence | Notes |
|------|-------|--------------------|-------|
| `docs/source/29703_1_Lienzo_del_modelo_de_negocio.pdf` (Business Model Canvas, Spanish edition) | Business Model Foundry AG (Strategyzer) | Creative Commons Attribution-ShareAlike 3.0 Unported. The notice is printed on the file itself: "Esta obra está sujeta a la licencia Reconocimiento-CompartirIgual 3.0 Unported de Creative Commons" (<https://creativecommons.org/licenses/by-sa/3.0/>). | Redistributed unmodified under CC BY-SA 3.0, **not** under MIT. |
| Canvas board of the results page (`frontend/src/components/CanvasBoard.tsx`) and canvas map above each step of the wizard (`CanvasMap` in `frontend/src/components/Stepper.tsx`, grid in `frontend/src/lib/canvasBlocks.ts`): the nine-block arrangement and the block names, adapted from the canvas above and annotated with the user's entries and the plan's figures | Business Model Foundry AG (Strategyzer) | Same licence, CC BY-SA 3.0 Unported. Adapted, not copied: the board is redrawn by the project's code and carries the financial annotations. | The adapted board as rendered (on screen and in print) is shared under CC BY-SA 3.0 and credits Business Model Foundry AG with a link to the licence (the wizard's footer does the same on every step); the code that draws it is MIT. No other Strategyzer material is reproduced. |
| Fonts Piazzolla and Chivo Mono, bundled into the built frontend (`frontend/dist/`) from the npm packages `@fontsource-variable/piazzolla` and `@fontsource-variable/chivo-mono`, and copied unmodified, with each package's `LICENSE`, into `landing/fonts/` for the landing page | The Piazzolla Project Authors (Huerta Tipográfica); The Chivo Project Authors (Omnibus-Type) | SIL Open Font License 1.1, stated in each package's `LICENSE` file (<https://openfontlicense.org>). | Served unmodified with the site, under the OFL, **not** under MIT. |

## Used as cited facts (values reproduced with attribution, files not redistributed)

| Item | Owner | Licence / evidence | Where it appears |
|------|-------|--------------------|------------------|
| Country risk premiums and equity risk premiums (`ctrypremJuly26.xlsx`) | Aswath Damodaran, NYU Stern | Informal permission, not a formal licence: "I hope you find this data useful and there are no strings attached." and "I want the data to be widely used" (<https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datahistory.html>). Values are quoted with attribution and edition date; the workbook is not redistributed. | `src/core/valuation/wacc.py`, `data/macro/*.yaml` |
| Industry betas (`betaGlobal.xls`) | Aswath Damodaran, NYU Stern | Same as above. | `src/core/valuation/industry_betas.py` |
| Country population, GDP and macro indicators | World Bank Group | Creative Commons Attribution 4.0 (CC BY 4.0): "licenses datasets under the Creative Commons Attribution 4.0 International license" (<https://datacatalog.worldbank.org/public-licenses>). | `src/core/market/demographics.py`, `data/macro/*.yaml` |
| City populations (World Urbanization Prospects) | United Nations, DESA, Population Division | Not verified. | `src/core/market/demographics.py` |
| Company financial figures (Ecopetrol, YPF, Walmart de México) | The issuers; filed with the U.S. SEC (Form 20-F) and the Bolsa Mexicana de Valores | Public regulatory filings. Individual figures are quoted with a citation; the filings are not redistributed. | `tests/integration/`, `docs/cases/` |
| Industry margins and working-capital ratios, emerging markets (`marginemerg.xls`, `wcdataemerg.xls`, edition of 5 January 2026) | Aswath Damodaran, NYU Stern | Same as above. Ratios by industry are reproduced in `data/reference/industry_margins_emerging.json` with attribution and the hash of each workbook; the workbooks are not redistributed. | `scripts/import_industry_margins.py`, `src/core/canvas/analysis.py` |
| Minimum wages, tax rates, depreciation rates, employer charges, inflation, lending rates, survival of new firms and sales per business for Argentina, Brazil, Chile, Colombia, Mexico and Peru | The governments, tax authorities, central banks, financial regulators and statistics offices listed in `data/sources/sources.yaml` | Official legal texts and official statistics, read on 2026-11-30. No licence statement was found in the files read. Individual figures are quoted with source, locator and date; no document or dataset is redistributed. Two items were read in copies outside the issuing body and say so in the country file: Brazil's depreciation annex and Colombia's inflation target. | `data/countries/*.yaml`, `docs/questionnaire.md` |
| Cost of salaried labour in Latin America (data file of Alaimo, Bosch, Gualavisí and Villa, 2017) | Inter-American Development Bank | Published on the bank's open-data site; its licence terms were not verified. Three figures of its sheet 2.7 are quoted for Mexico and one component (8.3%) for Peru, with attribution; the file is not redistributed. | `data/countries/mx.yaml`, `data/countries/pe.yaml` |
| Surveys of inflation expectations (Argentina REM, Brazil Focus, Mexico Encuesta de Expectativas, Chile Encuesta de Expectativas Económicas, Peru Encuesta de Expectativas Macroeconómicas, Colombia Encuesta mensual de expectativas de analistas económicos) | The central banks of those countries | Official statistics, read on 2026-11-30 (Colombia: transcribed on 2026-12-22 from the December 2026 file); no licence statement found, except for the Banco de la República, whose legal notice prohibits commercial or promotional use and transformation without prior written authorization (not requested: free tool only). Expectations by year (medians where the source identifies them) are quoted with source and date in `data/countries/*.yaml`; no file is redistributed. | `data/countries/*.yaml`, `docs/questionnaire.md` |
| Depositary-share ratios on the cover of Form 20-F (Ecopetrol FY2021, company copy; YPF FY2023, copy hosted by AnnualReports.com) | Ecopetrol S.A., YPF S.A. | Public regulatory filings. The ratio is quoted with a locator; the filings are not redistributed. | `data/cases/ecopetrol_fy2023.yaml`, `data/cases/ypf_fy2023.yaml` |
| Price targets in force on 2023-12-29 (Ecopetrol USD 12.00, YPF USD 18.00 per ADS) | UBS, research disclosure pages | Public disclosure pages of the broker; quoted with attribution as a comparison, never as validation. | `data/cases/ecopetrol_fy2023.yaml`, `data/cases/ypf_fy2023.yaml`, `docs/cases/` |
| Sell-side figures (price targets, discount rates) | The respective brokers | The underlying reports have not been located. The figures are attributed, unverified data and are not used as evidence of accuracy. | `tests/integration/`, `examples/generate_report.py` |

## Concepts credited (no text or artwork reproduced)

The canvas modules in `src/core/canvas/` implement ideas described in
*Business Model Generation* (Osterwalder & Pigneur, 2010), *Value Proposition
Design* (Osterwalder et al., 2014) and *Testing Business Ideas* (Bland &
Osterwalder, 2019). The descriptions in the code are the project's own
wording. This project is not affiliated with or endorsed by Strategyzer AG or
John Wiley & Sons.

## Removed from the repository tree

These files were published up to release `v0.2.0` (commit `651289e`) and were
removed afterwards. For the third-party items the reason is that no
redistribution permission is documented. The workshop workbook is the
repository owner's own work and is listed here only because it was removed in
the same change. All of them remain reachable in the git history until that
history is rewritten, which is tracked as a separate decision.

| Item | Owner | Why it was removed | How to obtain |
|------|-------|--------------------|---------------|
| Seven Strategyzer worksheets and slide sets (`docs/source/29701`, `29702`, `29704`, `29705`, `29708`, `29719`, `29720`) | Strategyzer AG / Business Model Foundry AG | Each file carries "Copyright Strategyzer A.G." or "Copyright Business Model Foundry AG" and no open licence. One of them states: "Las diapositivas y las imágenes son propiedad de Strategyzer A.G. y no pueden ser utilizadas en otros productos o software." | From the publisher: <https://www.strategyzer.com/library> |
| `docs/source/Guía Usuario.pdf` ("Planeación Financiera bajo CANVAS") | Text: Andrés Felipe Giraldo M. (the repository owner). Graphic design: Harold Mauricio Ramos P. | The text is the owner's own work. The PDF as laid out also carries the designer's work, and his permission to redistribute it is not on file. | From the owner. |
| `docs/assets/PlaneacionFra_CANVAS_original.xlsm`, `docs/assets/Workshop_Original_README.md`, `docs/vba_original/` (13 VBA modules) | The repository owner (own work, not third-party material) | Removed in the same change as the guide. The engine and its tests do not need it; publishing it again is the owner's decision. | From the owner. |
| `data/macro/EMBI_Latam_BCRD.xlsx` (EMBI spreads, daily series) | J.P. Morgan (index owner); republished by Banco Central de la República Dominicana | J.P. Morgan index material states: "This Material or any portion hereof may not be reprinted, sold or redistributed without the written consent of J.P. Morgan." (<https://www.jpmorgan.com/markets/index-research/composition-docs>). The central bank's site is marked "Todos los derechos reservados". | See `data/macro/EMBI_LATAM_README.md`. |
