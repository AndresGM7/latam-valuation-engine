# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The landing shows the result of the plan in one view with five tabs (month by
  month, loan, where the sales go, value over time, inflation scenarios). Each
  has its own filter (a year or the whole horizon, capital and interest or the
  balance owed, one cost line to highlight, which series to draw), a readout
  line that follows the cursor and a table of its data. The data is drawn in
  greys and the accent colour marks only what is chosen. The charts are
  generated from the engine's output for the example in the repository, with the
  rest of the documents, so they cannot drift from the code.
  Even years sit on a lighter band (and lighter bars month by month) so the years
  tell apart without a second hue, and each tab carries a small star that lights
  up in the accent colour when it is the one open.
- "Solidez del plan" in the results: the loan split into capital, interest and
  payment with the balance still owed; where each year's sales go (cost of goods
  sold, payroll, other expenses, distribution, depreciation, interest, taxes);
  the value of the business at the end of each year, in the money of each year
  and in the prices of year 1, and net of the debt still owed; the net present
  value if inflation were two or four points higher or lower in every year, with
  the owners' return and the loan rate left as stated and moved along with
  inflation; and margins and two coverage ratios (interest, and payment: cash
  before the loan after the taxes actually paid, with the last year leaving out
  the recovery of working capital because the business goes on). Every
  chart comes with a table and a note on how to read it. The new `solidity`
  block of the response is read from the yearly plan: no new assumption enters
  the valuation.
- Monthly view of the plan. Each year's sales are spread over its twelve months
  with a seasonality the user states (12 weights, January first, plus the month
  in which year 1 starts) and with prices rising inside the year. The months add
  up to each yearly figure, so the net present value and the yearly plan do not
  change; what is new is the month in which the business needs the most cash
  (`peak_funding_need_monthly`, `peak_funding_month`, and its range in the
  simulation), the monthly series in the response (`monthly`) and a chart and
  table in the results. The wizard offers starting shapes for food, appliances,
  apparel and cars; they are illustrative, not measured, and the user is asked
  to replace them with the sales of a comparable business. Not modelled:
  customers arriving during the year and months of delay between a sale and the
  cash. Taxes, working capital and purchases of assets are spread evenly over
  the months of their year.
- Wizard visuals, in step with the landing: translucent glass panels for the
  figure tiles and the printed board's screen version, a slow drifting light
  behind the page, a short fade-in when the step changes, and a highlighted
  current step in the list. All the movement (the drifting light, the fade-in, the
  list transition) is off under `prefers-reduced-motion`, and the glass and
  the light do not apply when printing, and the fit badge in the
  review step now reads "confianza baja / media / alta" instead of the English
  "low / medium / high".
- Landing visuals: glass panels (translucent border, blur, inner highlight) for
  the hero canvas, the block panel, the country explorer and the new WACC
  comparison bars; a slow drifting background light; a sticky blurred header;
  an automatic tour of the nine blocks with a pause button (stops on the first
  click and is off under `prefers-reduced-motion`); numbers that count up when
  the country changes; sections that fade in on scroll. With reduced motion
  the tour, the count-up and the fade-in are off; without JavaScript the country
  table and the text stay, and the interactive explorer, the tour and the bars
  (which need it) do not appear; a note points to the table.
- Link to strategyzer.com next to every credit to the canvas authors (landing
  hero, credits section and footer, wizard footer and welcome step, printed
  canvas note, README).
- Credit to the canvas authors: a "Créditos" section on the landing, and the
  footer of the wizard, the printed canvas note and the README now name Alexander
  Osterwalder and Yves Pigneur (Strategyzer AG) as the creators of the Business
  Model Canvas, say that this is a modified version shared under CC BY-SA 3.0,
  and state that the project is not affiliated with or endorsed by them.
- Landing: the canvas in the hero is interactive (each block says which
  numbers the wizard asks for it and which country parameters it touches) and
  a new "Explora un país" section lets the reader switch between the six
  countries and see their headline parameters, each marked as fact (with its
  source link and date) or assumption, plus the default cost of capital. The
  data is generated from the country files and the engine
  (`scripts/generate_docs.py`, block `country-data`) and checked against the
  raw YAML in `tests/unit/test_docs_consistency.py`.
- A canvas map above every step of the wizard: the nine blocks with what the
  user has written in each, filling in as they type (before the step saves),
  the block(s) of the current step lit and a mark on the blocks whose plan
  figures are stated. The list of steps sits beside it on wide screens.
- The canvas wizard asks the questionnaire of `POST /api/v1/canvas/plan`,
  each question in the step of the canvas block it belongs to
  (`docs/questionnaire.md`, section 1): market size under Customer segments,
  price and variable cost under Value proposition, channel costs under
  Channels, penetration and growth under Revenue streams, assets, people,
  capacity, overheads and supplier terms under the key blocks, and the
  industry, first year and financing beside the cost structure. The canvas
  and the plan are one set of answers.
- A Customer relationships step (step 5): the kind of relationship with each
  segment, kept on the segment, and the collection terms of the plan; each
  kind can fill in the terms the 2016 workbook attached to it, except
  co-creation, which the workbook has no profile for.
- `metrics.business_model_fit`: a 0-100 heuristic score of the plan's own
  numbers (contribution margin and coverage of the year-1 fixed costs),
  computed by the engine. It replaces the browser's USD-based score.
- The review step sends the plan to the engine; the results page shows the
  central case year by year, the simulated range with its 95% interval, the
  sensitivity of the net present value, the checks with their sources and the
  country parameters used.
- A canvas board at the top of the results page: the nine blocks of the
  canvas, each with up to four names the entrepreneur wrote (Cost structure
  follows from the others) and the figures of the plan placed as the table
  in `docs/questionnaire.md` says, the checks drawn on the block they
  concern, and the plan's key figures above. "Imprimir lienzo" prints the
  board on a landscape sheet with the disclaimer and the CC BY-SA 3.0
  attribution of the canvas layout, and the checks with their sources on the
  next sheet. In the tested examples the board took one sheet, and two when
  every block had six long names.
- The break-even check rounds the units up, as the board does.
- The wizard keeps its draft in the browser's local storage, without expiry,
  so a reload or a closed tab no longer loses the answers already saved. The
  plan's fields save as they change; the canvas forms of steps 2, 3, 4, 6 and
  7 save when the step is left with "Siguiente", so what was typed in them
  before a reload is lost. A stored draft is read field by field and list item
  by list item: an unknown field is dropped, a field of the wrong kind or
  outside its closed list falls back to its default. Writes wait for a pause
  in typing and happen at once when the page is left; another open tab of the
  wizard follows the latest saved draft. The first step says when the browser
  cannot keep the draft, and "Borrar respuestas y empezar de nuevo" clears it
  (a result already calculated can stay in that tab's history).
- `values` on every check of the plan evaluation: the figures of its message,
  from which the wizard writes the check in Spanish (the API keeps English).
  A test runs plans that reach all fourteen checks and fails if a Spanish
  template reads a figure the engine does not send; the contract script
  renders every check of its samples.
- `metrics.payroll_year1` in the plan evaluation: the year-1 cost of the
  staff by area, employer charges included.
- `GET /api/v1/canvas/industries`: the industry names that enable the
  market-return and margin checks.
- `frontend/scripts/check-plan.mjs`: sends the wizard's own request bodies,
  including the edge values the form accepts, to a running API, and checks
  that the form stops every value outside the engine's bounds; the Docker job
  of the CI runs it.
- Tests that the wizard's payment-term presets equal the workshop tables, that
  each relationship type proposes the profile decided for it, that the
  results page names every sensitivity driver and every part of the
  business-model fit, and that the canvas board places and names every check
  the engine can emit.

### Changed

- Colombia: expected inflation now follows the median answers of the Banco de la
  República monthly expectations survey of December 2026 (published 16 December):
  6.86 % for 2026, 5.31 % for 2027, 4.00 % for 2028 and 3.30 % for the long run
  (the 3 % target stays in the note). The values were transcribed by a research
  assistant from the bank's file and have not been opened with the maintainer's
  own tools, and the bank's legal notice reserves commercial use, so this data
  stays in the free tool. The country review date moves to 22 December 2026.
- Amounts of money now always show two decimals in the wizard and on the
  landing ("COP 1.750.905,00", "BRL 1.621,00"), so a figure such as 1.621 is
  never read as one thousand six hundred twenty-one when the reader expects a
  decimal point. The separators do not follow the country: they stay as in
  Colombia and Argentina (period for thousands, comma for decimals). The yearly table, the ledger of country
  data and the chart tooltips follow it; counts
  (units, people, scenarios) stay whole numbers and percentages keep their
  precision. The review step stopped using the browser's Spanish locale, which
  left four-digit numbers without a thousands separator.
- The customer step and the value proposition step no longer use the
  "jobs / pains / gains" headings or the pain-reliever / gain-creator wording:
  each segment answers three questions of its own ("¿Qué necesita resolver o
  lograr?", "¿Qué le frustra o le cuesta hoy?", "¿Qué resultado o beneficio
  busca?") and the value proposition answers "¿Qué alivia tu producto?" and
  "¿Qué beneficio crea?". The fit notes are in Spanish. The data model and the
  API field names are unchanged; what changed is the step titles and the notes.
- Spanish copy made neutral for Latin America: "hoja A4 horizontal" (not
  "apaisada"), "Impuesto de renta a empresas" (not "a las sociedades"),
  "aportes y prestaciones del empleador" (not "cargas"), "envíos" (not
  "domicilios"), "titular" (not "headline"), and "Toca o haz clic".

- Default WACC inputs move to Damodaran's July 2026 edition (mature premium
  4.20%, was 4.23%; file `ctrypremJuly26.xlsx`, SHA-256 in `wacc.py`) with the
  U.S. Treasury 10-year rate of 4.45% that the same edition uses, so the rate
  and the premiums share one date (it was 4.18%, the yield of 2025-12-31).
  Mexico is rated Baa3 in that edition (was Baa2): its default WACC rises and
  now equals Colombia's premiums. With beta 1.2 and 30% debt, WACC is Colombia
  11.76% (was 11.71%), Argentina 19.62% (19.95%), United States 9.19% (8.99%).
  Today's Treasury yield is higher (4.88% on 2026-12-11); pass your own `rf`
  when your valuation date differs.
- The landing page (`landing/`) is rebuilt in Spanish with the identity of the
  wizard: it presents the canvas wizard (not only the WACC), a table of the
  parameters of the six countries generated from `data/countries/`, and the
  limits of the tool. Fonts are served from `landing/fonts/` (no Google Fonts
  request). The earlier claims about EMBI risk, a "Big 4" audience and a
  self-serve PDF report are gone.
- Country files refreshed on 2026-12-12 against the primary sources, each
  figure re-read the same day: Argentina (REM of November: 2026-2028 and the
  long-run rate; minimum wage of 1 December), Brazil (Focus of 4 December;
  IPCA of November), Chile (CPI of November), Colombia (CPI of November),
  Mexico (Banxico survey of November; INPC of November; note on the decree of
  13 November 2026) and Peru (CPI and small-business loan rate of November).
  Every figure is cited with its table, date and respondents. Nothing
  newer than the review date is used.
- The wizard's look: a dark page with ivory text and one coral accent,
  Piazzolla and Chivo Mono served from the build (no request to Google
  Fonts), sections separated by rules instead of nested cards, figures in
  tabular digits. Printing the canvas still gives a white sheet: the colors
  are CSS variables that the print styles redefine.
- The sensitivity tornado is drawn in SVG on one explicit scale. The
  recharts chart it replaces drew the bars off its own axis: they did not
  start at zero and their length did not match the ticks (the listed values
  below the chart were right). `recharts` is no longer a dependency; the
  bundle goes from 811 kB to about 430 kB.
- The wizard's copy is in Spanish: channel phases, the segment's jobs, pains
  and gains, the value proposition's fields, revenue streams, key blocks and
  the experiment library, which also lists its duration in days. The results
  ledger shows rates as percentages, years, monthly amounts with their
  currency and the carry-forward rule in Spanish; the engine's English
  disclaimer under the Spanish one is gone.
- Ledger sources and check references omit a locator or date the datum does
  not have; they printed Python's `None` (13 ledger rows across the six
  countries, also in `docs/questionnaire.md`).
- `GET /api/v1/health` reports the package version (it said 0.1.0); the
  frontend package is 0.3.0 like the engine. The header no longer links to
  `localhost:8000/docs`, and the footer no longer shows a made-up version.
- The rows of key resources, activities and partners lay their fields across
  the width (each field took one twelfth of it).
- The wizard offers the six countries with a country file (AR, BR, CL, CO,
  MX, PE) and a horizon of 3 to 10 years. The unlevered-beta field is gone:
  the industry chosen in the plan sets the beta of the reference check.
- The wizard's step follows the URL, so the header link and the browser's
  Back and Forward buttons no longer leave the stepper on another step.
- The break-even no longer turns a variable cost and a channel cost that take
  the whole price (for example 95% and 5%) into a floating-point margin of
  2.8e-17 per unit and a break-even of trillions of units: the plan reports no
  margin per unit, as it does above 100%.
- The calendar year of year 1 can be any year from 2000 to 2100 (the selector
  offered the current year and the five after it); only a four-digit year is
  stored. A year-1 penetration of 0% shows a notice: the plan sells nothing
  that year.
- Renaming a customer segment renames it in the value propositions that
  target it, following each segment by a key, so reordering, adding or
  removing segments does not move a target; a removed segment leaves them.
- The results page shows the stepper on step 11, and the hint of the
  terminal-value share names its denominator (all flows from year 1).
- CI runs `actions/checkout@v5`, `actions/setup-python@v6` and
  `actions/setup-node@v5`, which run on Node 24.

### Removed

- The canvas's USD fields (ARPU, year-1 volume and growth of each revenue
  stream, capex of resources, opex of activities, cost of partners, the
  cost-structure block's fixed costs and variable share, each channel's cost
  share), which never reached the engine and could contradict the plan.
  In Python: those fields, `CostStructure`, `RevenueStream.tiers`,
  `BusinessModel.customer_relationships` (relationships live on each
  `CustomerSegment`), `BusinessModel.to_financial_inputs()`, its
  `total_*` properties and `compute_business_model_fit`. In the wizard:
  the financial-plan step (`/plan` now opens the cost-structure step) and
  its "copy the canvas shares" button. The wizard's unused
  `beta_unlevered` field and the API client's helpers for
  `/valuation/wacc`, `/valuation/dcf` and `/valuation/macro/{country}`, which
  nothing called.
- The results page no longer calls `/valuation/dcf`, `/valuation/wacc` and
  `/macro`; the naive market-size estimate of the review step is removed.

## [0.3.0] - 2026-12-01

Tag `v0.2.0` was published while the package metadata still read `0.1.0` and
its entry below is marked "in development"; both are left as they were.

### Added
- `frontend/src/lib/wizardStore.tsx`, the state of the canvas wizard, which
  every step imports. It existed only on the author's other machine because the
  unanchored `lib/` rule of `.gitignore` ignored it (the rule is now `/lib/`).
  The wizard type-checks and builds again, and CI has a `frontend` job that runs
  `npm ci` and `npm run build`. The Docker smoke test also calls the
  questionnaire's country endpoint.
- Tax losses carried forward (`core.financiero.tax_losses`, `PlanInputs.loss_carryforward`),
  with the rule of each country in its file: Colombia 12 years; Mexico 10 years,
  indexed; Argentina 5 years, indexed; Chile no limit, indexed; Peru 4 years
  (system a, the default); Brazil no limit, 30% of each year's profit.
- Expected inflation by calendar year in the country files, from the official
  survey of forecasters of each country (the median where the source identifies
  it), with a long-run rate after the last surveyed year. The questionnaire states the calendar year of year 1
  (`first_year`); without it, the plan starts the year after the country data was
  reviewed, and the output says so.
- Case results give the value per depositary share (`value_per_ads`). Ecopetrol:
  20 ordinary shares per ADS, read on the company's Form 20-F; YPF: one Class D
  share per ADS, read on the 2023 Form 20-F. The case documents put unverified
  sell-side figures next to the output in the same unit, and quote the UBS
  targets in force on the price date as a comparison, not as validation.
- The questionnaire: from answers about a business model to a financial plan.
  - `src/core/canvas/workshop_2016.py` ports the questionnaire of the 2016
    workbook as it is. Golden test `tests/golden/workbook_questionnaire_483542c4.json`:
    the tables in code equal the sheets, the panel answers plus the cached
    random cells give the 24 chain inputs Excel cached and the net present
    value of the saved run, and a seeded simulation agrees with the 500
    iterations stored in the workbook within sampling error.
  - `src/core/canvas/questionnaire.py` is the recommended model: payroll for
    twelve months with employer charges, assets at quantity times unit cost and
    replaced when their life ends, one inflation assumption for prices and
    costs, and customers that grow from a first-year penetration up to a stated
    ceiling. Penetration, ceiling and growth have no default.
  - `src/core/canvas/analysis.py`: central case, simulated range, one-at-a-time
    sensitivity, checks against outside references and a ledger of the country
    parameters used. Every result carries a disclaimer: it is an estimate, not
    an appraisal.
  - `src/core/canvas/country.py` and `data/countries/{ar,br,cl,co,mx,pe}.yaml`:
    minimum wage, corporate tax rate, inflation, employer cost factor,
    depreciation lives, a published small-business loan rate, survival of new
    firms and sales per business where official figures exist. Each value is a
    fact with source, locator and date, or an assumption with its reasoning.
  - `data/reference/industry_margins_emerging.json`, built by
    `scripts/import_industry_margins.py` from Damodaran's industry files: a
    reference class for margins, never a default.
  - `POST /api/v1/canvas/plan`, `GET /api/v1/canvas/countries` and
    `GET /api/v1/canvas/countries/{country}`. One request simulates at most 5,000
  cases and accepts at most 50 assets, 50 roles and 500 characters per text.
  - `docs/questionnaire.md`, with the country table and a worked example
    written by `scripts/generate_docs.py`.
- Financial chain: `PlanInputs.capex` (capital expenditure after year 0) and
  `PlanInputs.terminal_capex` (the reinvestment a perpetuity assumes).
- `scripts/generate_docs.py` writes every engine figure quoted in `README.md`,
  `landing/index.html`, `docs/methodology.md` and `docs/cases/`, and a
  machine-readable copy in `docs/generated/figures.json`. Facts, assumptions
  and model outputs are kept in separate tables. The test suite fails when a
  generated block is out of date.
- Company scenarios as structured data: `data/cases/*.yaml` and the source
  registry `data/sources/sources.yaml`, loaded and evaluated by
  `src/core/valuation/cases.py`. Every input is a fact (source, locator, date),
  a labelled assumption or an unverified reference; unverified references
  cannot enter a calculation.
- `convert_rate_between_currencies`, to restate a discount rate with the
  inflation differential.
- `docs/ERRATA.md`, `docs/cases/Ecopetrol_2024.md`, `docs/cases/YPF_2024.md`
  and `scripts/benchmark_monte_carlo.py`.

- `src/core/financiero/`: loan table, income statement, working capital and
  free cash flow ported from the original workbook, with `financial_plan` to
  run the chain. A golden test compares the port with one fixed run of the
  workbook (`tests/golden/workbook_run_483542c4.json`: numbers, cell addresses
  and formulas only). Two conventions: `TEXTBOOK` (default) and
  `WORKBOOK_2016`, which reproduces three departures of the workbook. Under
  `TEXTBOOK` the investor flow adds only the tax actually saved by interest,
  and the valuation series with perpetuity funds the growth of working
  capital instead of liquidating it.
- `internal_rate_of_return`: solved over the complete sequence, with a stated
  domain; reports `unique`, `none` or `multiple` and never picks among several
  rates.
- `run_monte_carlo_enterprise_value`: a separate mode with a Gordon-growth
  terminal value.

### Changed (questionnaire)
- Argentina's expected inflation is the market's median path (30.4% for 2026,
  21.9% for 2027, 15.3% for 2028 and after) instead of the latest twelve-month
  reading of 33.1% held for every year.
- A replacement asset costs its price in the prices of the year it is bought, like
  every other cost of that year. It was indexed one year too many.

### Changed (financial chain)
- `financial_plan` takes no loan when the year-0 outlay is not positive (no
  assets and suppliers financing the first year). It used to compute a negative
  loan. Plans with a positive outlay are unchanged.

### Changed (Monte Carlo and API)
- `run_monte_carlo` is documented as a project net present value without
  terminal value. Its TIR samples are solved rates (NaN where a sample has no
  unique rate), replacing a linear proxy.
- `MonteCarloConfig` no longer accepts `tax_rate_pct` or the four `rotacion_*`
  fields, which were ignored. `MonteCarloResult.tir_inv_samples` was removed:
  the project mode has no financing, so it has no investor rate.
- `POST /valuation/dcf`: `tir_inversionista_mean` was removed,
  `tir_proyecto_mean` is a fraction or null, and
  `tir_share_without_unique_root` was added.

### Changed (results change)
- `DEFAULTS_2026` now quotes Damodaran's January 2026 edition for all seven
  countries, with row references. Mexico, Chile, Brazil, Peru and the United
  States previously held values that matched no edition checked. The risk-free
  rate is the U.S. Treasury 10-year yield of 2025-12-31 (4.18%, was 4.30%).
- The default cost of debt is a dollar rate (risk-free rate plus the sovereign
  default spread). It was a local-currency lending rate marked as a
  placeholder, mixed with a dollar cost of equity.
  Example (unlevered beta 1.2, 30% debt): Colombia 14.01% -> 11.71%,
  Argentina 26.76% -> 19.95%, United States 10.73% -> 8.99%.
- `INDUSTRY_BETAS` matches Damodaran's January 2026 global file for 59
  industries. Sixteen rows differed (Oil/Gas (Integrated) was 0.764, the file
  says 0.593) and "Retail (Online)" is not in that file and was removed.
- The Ecopetrol, YPF and WALMEX cases were rebuilt from primary sources with
  a share price of 2023-12-29 (retrospective scenarios). Value per share:
  Ecopetrol USD 14.04 (unit undefined) -> USD 0.698 per ordinary share, after
  deducting minority interests; YPF USD -14.67 -> USD -12.45, with leases as
  debt and minority interests deducted; WALMEX MXN 51.45 -> MXN 39.02. Details in `docs/cases/`.
- `WACCInputs` rejects unknown fields and a separate country risk premium on
  top of a total ERP. `terminal_value_two_stage` lost its `fade_years`
  argument, which was never used. `beta_for_index_country` raises when a
  sector of the index has no beta instead of returning a partial sum.
- The `/dcf` endpoint documents that cash flows must be in U.S. dollars, the
  currency of the default WACC.
- The integration tests are calculation tests (independent recomputation and
  regression pins). Tests that compared outputs with unverified sell-side
  figures inside wide bands were removed.
- `examples/generate_report.py` reproduces the historical v0.2 report under a
  different file name and with a notice on the cover.

### Removed
- Unsupported statements: "30-60%" overvaluation, "10,000x faster than VBA",
  "~120 ms", every claim of being unique among open-source tools, and the
  United States column of the WALMEX cross-country table.
- Third-party material without documented redistribution permission was removed
  from the repository tree: seven Strategyzer worksheets and slide sets, the
  user guide as a designed PDF (its graphic design is by a third person) and
  the EMBI workbook
  (`data/macro/EMBI_Latam_BCRD.xlsx`). The workshop workbook and its 13 VBA
  modules, which are the repository owner's own work, were removed in the same
  change. See `THIRD_PARTY.md` for owners, licence evidence and how to obtain
  each item. The files remain in the git history of releases up to `v0.2.0`.

### Changed
- The EMBI loader reads a user-supplied workbook (default path or the
  `EMBI_DATASET_PATH` setting). Without it, `load_embi()` raises
  `FileNotFoundError` and the EMBI endpoints answer `503`.
- `tests/unit/test_embi.py` runs against a synthetic workbook built at test
  time. Three tests that asserted on the bundled real data (staleness within 14
  days, Argentina and Chile ranges) were dropped with the data file.

### Fixed
- `docs/source/README.md` no longer states that all Strategyzer material is
  CC BY-SA 3.0 (only the Business Model Canvas is), and
  `data/macro/EMBI_LATAM_README.md` no longer describes the EMBI data as public
  domain or as the default source of the country risk premium.

## [0.2.0] - 2026-11-26 (in development)

### Added
- **Business Model Canvas + Value Proposition Design modules** (`src/core/canvas/`).
  Implements the Osterwalder 9-block BMC + VPD jobs/pains/gains + 3 types of fit.
  Credits: Osterwalder & Pigneur (2010), Osterwalder et al. (2014), Bland & Osterwalder
  (2019), and the user's own "Planeación Financiera bajo CANVAS" methodology
  (A. Giraldo & H. Ramos).
- **Bland & Osterwalder's 44 experiments library** — 17 experiments implemented
  with cost, duration, evidence_strength metadata.
- **EMBI Latam historical dataset** (`src/core/macro/embi.py`) — bundled from
  Banco Central de la República Dominicana. 18 countries, ~5,000 daily observations
  through 2026-11-24.
- **Market sizing module** (`src/core/market/`) — population data for 8 Latam
  countries + 14 major cities, TAM/SAM/SOM calculator.
- **Industry betas module** (`src/core/valuation/industry_betas.py`) — Damodaran
  Jan 2026 betas for 60 industries, indexed by sector.
- **WACC Path A/B decomposition** (`src/core/valuation/wacc.py`).
  Path A: Damodaran total ERP (recommended for CO/MX/CL/PE/BR).
  Path B: Decomposable mature ERP + CRP + FX risk (for AR, VE, hyperinflationary).
  Validator prevents double-counting between paths.
- **DCF extensions** (`src/core/valuation/dcf_extensions.py`).
  Three terminal value methods: Gordon Growth (standard), Normalized (cyclical),
  Two-Stage (capex-heavy businesses with negative early FCFs).
  Auto-detection picks the right method based on FCF stability.
- **Comparables module** (`src/core/comparables/bigfour.py`) — heuristic parser
  for McKinsey-style DCF reports + side-by-side comparison.
- **7 API endpoints** — health, WACC, DCF, macro, EMBI Latam (per-country + listing).
- **Ecopetrol integration test** (`tests/integration/test_ecopetrol_vs_sellside.py`).
  Validates our WACC and DCF against Bancolombia Equity Research Dec 2023.
  Results: WACC delta 0.33pp; DCF target within 7% of sell-side.
- **YPF integration test** (`tests/integration/test_ypf_vs_sellside.py`).
  Documents the Path B WACC for hyperinflationary economy + DCF limitation
  for resource companies. Honest about where DCF falls short.
- **Latam country expansion** — Mexico, Chile, Brazil, Peru added to Country enum
  with calibrated Damodaran defaults.

### Changed
- WACC model no longer double-counts Damodaran total ERP with separate CRP
  (validation now prevents this user error).
- Documentation expanded with full methodology lineage (USB-extracted PDFs in
  `docs/source/`).

### Anti-overfitting discipline
- All WACC/DCF improvements are general (work for any country/industry).
- YPF test documents DCF limitation rather than patching for YPF specifically.
- No company-specific parameters exist in core modules.

### Tests
- 67 passing (up from 48): 14 new unit tests, 2 new integration tests, 3 new country-expansion tests.
- No regressions.

## [0.1.0] - 2026-11-25

### Added
- Initial release of latam-valuation-engine.
- Vectorized Monte Carlo DCF (port of VBA from `PlaneaciónFra CANVAS.xlsm`).
- WACC with country risk premium adjustment.
- Macro snapshots (Damodaran + World Bank 2025/2026 data).
- FastAPI app with 4 endpoints.
- GitHub Actions CI (Python 3.11/3.12 + Docker smoke).
- GitHub Pages landing page.
- 34 tests passing.

[0.2.0]: https://github.com/AndresGM7/latam-valuation-engine/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/AndresGM7/latam-valuation-engine/releases/tag/v0.1.0
