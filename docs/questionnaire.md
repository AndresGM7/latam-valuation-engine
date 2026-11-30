# From the canvas to the numbers

A business model canvas says who the customers are, what they are offered and
what the business needs in order to deliver it. It does not say whether the
business pays. The questionnaire closes that gap: it asks questions an
entrepreneur can answer and turns the answers into a financial plan of three to
ten years (five by default),
a range of outcomes and a list of things to check before showing the plan to a
bank or an investor.

The result is an estimate built on the user's own assumptions. It is not an
appraisal or a valuation opinion, and every response says so.

Code: `src/core/canvas/questionnaire.py` (the model), `analysis.py` (what the
numbers say), `country.py` (country defaults), `workshop_2016.py` (the faithful
port of the original workbook). API: `POST /api/v1/canvas/plan`.

## 1. What is asked, and where it goes

| Canvas block | Question | Line of the plan |
|---|---|---|
| Customer segments | How many people or businesses are in the segment, and where that number comes from | Market size |
| Value proposition | Price of one unit; variable cost as a share of the price; how often a customer buys in a year | Revenue, variable cost |
| Customer relationships | Share of sales on credit and days to collect | Receivables |
| Channels | Commissions, delivery and payment fees as a share of revenue; monthly marketing budget | Distribution and communication costs |
| Revenue streams | Lowest and highest share of the segment won in year 1, the ceiling, yearly growth | Units sold |
| Key resources | Assets (quantity, unit cost) and people (headcount, monthly salary) by area | Capital expenditure, depreciation, payroll |
| Key activities | Capacity in units a year; monthly overheads | Cap on units; fixed costs |
| Key partners | Share of purchases on credit, days to pay, days of inventory | Payables, inventory |
| Cost structure | Follows from the answers above plus the country defaults | Income statement |
| Financing (not a canvas block) | Share of the initial outlay borrowed, loan rate, return the owners require | Loan table, discount rate |

Everything is nominal and in the local currency. Prices, salaries, overheads
and the cost of replacing assets grow with one inflation assumption.

## 2. Demand is an assumption, and is treated as one

The weakest number in any plan is the share of the market the business will
win. No published, sourced benchmark for it was found: the "1% to 5%" figures
that circulate are stated without data. So the questionnaire offers no default
for penetration, its ceiling or growth. The user states them, the simulation
varies them, and the output compares the revenue they imply with what
comparable businesses actually sell, where official statistics exist.

In a simulated case the first-year penetration is drawn once between the two
stated bounds, customers then grow every year by a rate drawn between the
stated low and high (most likely value in between), and never exceed the
ceiling. Units are customers times purchases per customer, capped by capacity.

## 3. What comes back

- **Central case.** The plan with every uncertain quantity in the middle: units,
  revenue, operating profit, capital expenditure and free cash flow by year; net
  present value; the initial outlay and the largest cumulative cash shortfall
  (what has to be funded before the business pays for itself); the units needed
  to cover first-year fixed costs; and the share of the value that comes after
  the last projected year.
- **Range.** A simulation of the uncertain quantities: percentiles of the net
  present value, the share of cases with a positive value and the share in which
  the owners earn more than the return they require. The owners' value discounts what
  they put in and take out at their required return, and capitalises the flows
  after the horizon at that same return, once the loan is repaid.
- **Sensitivity.** How far the net present value moves when one driver goes from
  its low to its high value and the rest stay in the middle, largest first.
- **Checks.** Comparisons with references outside the plan. A check is a
  `notice` when the plan departs from the reference in the direction that
  flatters it, and `context` otherwise. A check never passes or fails a plan.
- **Ledger.** Every country parameter used, with its source or the reasoning
  behind it, and a mark on those the user overrode.

| Check | Reference |
|---|---|
| A salary under the legal minimum wage | Country file |
| Inflation used against the latest twelve-month reading | Statistics office or central bank |
| The owners' required return against a market cost of equity in local currency | Damodaran's country premiums and industry betas, restated with the inflation differential |
| The loan rate against a published small-business rate | Central bank or financial regulator |
| Most of the value after the horizon (above 75%) | The plan itself |
| Break-even units against the ceiling and the capacity | The plan itself |
| Net present value weighted by the survival of new firms | Official cohort studies, where they exist |
| Operating margin against listed companies of the industry | Damodaran, emerging markets |
| First-year revenue against the sales of comparable businesses | Official surveys and censuses, where they exist |

The survival-weighted value multiplies the flow of each year by the share of new
firms still alive at that age, with nothing recovered from a firm that closed.
After the horizon firms are assumed to keep closing at the yearly rate of the
last projected year, which is more than mature firms do; for a plan whose later
flows are positive that makes the figure conservative. It is shown next to the plain net present value and never
replaces it. If the
return the owners require already carries the risk of failure, using both counts
that risk twice.

## 4. Country defaults

Six countries have a file in `data/countries/`. Adding a country means adding
one file.

<!-- BEGIN GENERATED: country-defaults -->
| Country | Currency | Minimum wage, month | Corporate tax | Inflation used | Latest inflation | Employer cost factor | Lives: buildings / machinery / furniture / vehicles / computers | Small-business loan rate | New firms alive at 5 years |
|---|---|---|---|---|---|---|---|---|---|
| Argentina | ARS | 398,800 | 25.0% | 33.1% (a) | 33.10% (Oct 2026) | 1.3433 (a) | 50 / 10 (a) / 10 (a) / 5 (a) / 3 (a) | n/a | no official figure found |
| Brazil | BRL | 1,621 | 34.0% (a) | 3.0% | 4.63% (Oct 2026) | 1.4611 (a) | 25 / 10 / 10 / 5 / 5 | n/a | 37.3% |
| Chile | CLP | 553,553 | 27.0% | 3.0% (a) | 4.50% (Oct 2026) | 1.0680 (a) | 50 / 15 / 7 / 7 / 6 | n/a | 49.4% |
| Colombia | COP | 1,750,905 | 35.0% | 3.0% | 6.30% (Oct 2026) | 1.3301 (a) | 45 / 10 / 10 / 10 / 5 | 22.58% | 33.5% |
| Mexico | MXN | 9,577.22 | 30.0% | 3.0% | 3.75% (Oct 2026) | 1.2924 (a) | 20 / 10 / 10 / 4 / 3.33 | n/a | 35.7% |
| Peru | PEN | 1,230 | 29.5% | 2.0% (a) | 5.25% (Oct 2026) | 1.3547 (a) | 20 / 10 / 10 / 5 / 4 | 19.24% | no official figure found |

(a) marks an assumption: a figure built or chosen by this project, with its reasoning in the country file. Everything else is a fact with source, locator and date in `data/countries/` and `data/sources/sources.yaml`. Country files reviewed on 2026-11-30.
<!-- END GENERATED: country-defaults -->

How to read these defaults:

- **Corporate tax** is the general rate. Every one of these countries has a
  simplified regime for small businesses with lower or different taxes; none is
  modelled. The general rate overstates the tax of a business that qualifies.
  Chile has legislated a rate that falls every year until 2029; it is applied
  year by year when the questionnaire states the calendar year of its first
  year (`first_year`), and the output says so when it does not.
- **Inflation used** is the central bank's target where there is one. The latest
  reading is shown because in several countries it is far from the target.
  Argentina has no target; its latest reading is a placeholder to be replaced.
- **Employer cost factor** is the yearly cost of an employee divided by twelve
  gross monthly salaries. Each factor is built from the statutory charges that
  could be read, lists what it leaves out, and is closer to a floor than to an
  average. Chile's is low because Chile has no mandatory year-end bonus and its
  employer pension contribution is recent.
- **Lives** are the tax authority's depreciation rates expressed as years. They
  are ceilings for the tax deduction, used here as default useful lives and
  rounded up to whole years.
- **Small-business loan rate** is offered only where an official source
  publishes it as an effective annual rate, which is what the questionnaire
  asks for: Colombia and Peru. It is the lowest of the lines the country file
  lists for small firms, so that a notice means the plan borrows below all of
  those. The other country files quote what is published and say why it is not
  compared.
- **Survival** is defined differently in each country (formal firms, employer
  firms, establishments), and the cohorts are of different years. It is not
  comparable across countries.

## 5. A worked example

A lunch shop in Colombia. The answers are in
`examples/questionnaire_lunch_shop_co.json`; the segment size is illustrative.

<!-- BEGIN GENERATED: example-central -->
Amounts in COP, nominal. Engine output for the answers in `examples/questionnaire_lunch_shop_co.json`.

| | Year 0 | Year 1 | Year 2 | Year 3 | Year 4 | Year 5 |
|---|---:|---:|---:|---:|---:|---:|
| Units sold |  | 19,610 | 21,179 | 22,873 | 24,703 | 26,679 |
| Revenue |  | 470,635,200 | 523,534,596 | 582,379,885 | 647,839,384 | 720,656,531 |
| Operating profit |  | 21,407,413 | 41,229,003 | 63,781,106 | 89,385,709 | 118,401,443 |
| Capital expenditure | 53,000,000 | 0 | 0 | 0 | 0 | 6,955,644 |
| Free cash flow | -46,528,766 | 20,542,185 | 33,507,974 | 48,257,787 | 65,001,947 | 65,996,266 |

| Central case | |
|---|---:|
| Net present value at the cost of capital (25.40%) | 179,664,421 |
| Present value of the owners' flows at their required return | 136,884,205 |
| Initial outlay (assets plus first-year working capital) | 46,528,766 |
| Largest cumulative cash shortfall | 46,528,766 |
| Year in which cumulative cash flow turns positive | 2 |
| Units to cover first-year fixed costs | 17,789 |
| Units sold in year 1 | 19,610 (54.5 a day) |
| Share of the value that comes after year 5 | 50.0% |
| Net present value weighted by the survival of new firms | 28,286,651 |
<!-- END GENERATED: example-central -->

<!-- BEGIN GENERATED: example-uncertainty -->
2,000 simulated cases, seed 2026. Amounts in COP.

| Net present value | |
|---|---:|
| 5th percentile | -149,321,359 |
| 25th percentile | 23,144,873 |
| Median | 201,536,121 |
| 75th percentile | 311,030,374 |
| 95th percentile | 372,096,618 |
| Mean | 160,538,514 |
| Share of cases with a positive value | 77.5% (95% interval 75.7% to 79.3%) |
| Share of cases in which the owners earn more than their required return | 75.3% |

| Driver, one at a time | Low | High | Net present value at low | at high |
|---|---:|---:|---:|---:|
| first-year penetration | 1.50% | 3.50% | -213,035,132 | 370,753,433 |
| yearly growth of customers | 0.0% | 20.0% | 29,762,941 | 284,120,853 |
| price | -10% | +10% | 96,560,477 | 262,306,803 |
| variable cost share | 40.5% | 49.5% | 253,677,916 | 105,650,926 |
| payroll | -10% | +10% | 220,203,480 | 139,125,362 |
| required return of the owners | 28.0% | 32.0% | 192,720,855 | 167,789,481 |
<!-- END GENERATED: example-uncertainty -->

<!-- BEGIN GENERATED: example-checks -->
| Level | Check | Reference |
|---|---|---|
| context | Prices and costs are indexed at 3.0% a year. The latest twelve-month inflation in Colombia is 6.3%. | Boletín técnico, Índice de Precios al Consumidor, octubre de 2026, DANE, Summary: twelve-month change of the consumer price index (as of 2026-10-31). https://www.dane.gov.co/files/operaciones/IPC/oct2026/bol-IPC-oct2026.pdf |
| context | The owners' required return (30.0%) is at or above the cost of equity of a diversified investor in Colombia (12.7% in COP, from unlevered beta 0.63 of 'Restaurant/Dining' and 3.0% expected inflation). An owner whose wealth is concentrated in the business usually requires more. | Damodaran country risk premiums and industry betas, January 2026 edition (see THIRD_PARTY.md). |
| context | The loan rate (32.0%) is at or above the published reference for small-business credit (22.6%). | Certificación del Interés Bancario Corriente, vigencia 1 a 30 de noviembre de 2026 (Resolución 1707 de 2026), Superintendencia Financiera de Colombia, Line "Crédito productivo rural" (as of 2026-11-01). https://www.superfinanciera.gov.co/publicaciones/10116308/superfinanciera-certifica-el-interes-bancario-corriente/ Note: Interés Bancario Corriente certified for 1 to 30 November 2026; it is replaced every month. This is the lowest of the productive-credit lines certified: larger productive credit 28.23%, urban productive credit 39.91% and urban popular productive credit 58.96%. A loan rate under it is below every one of them. |
| context | Covering the first-year fixed costs takes 17,789 units; the central case sells 19,610 in year 1 (54.5 per day over 360 days). |  |
| context | In Colombia, 34% of new firms are still operating after 5 years. Weighting every year's flow by the share of firms still alive gives a net present value of 28,286,651 COP, against 179,664,421 if the plan holds. | La supervivencia empresarial en Colombia, Confecámaras, First paragraph (as of 2022-12-31). https://confecamaras.org.co/estudio/la-supervivencia-empresarial-en-colombia/ Note: Firms registered in the chambers of commerce in 2017 that were active at the end of 2022 (formal firms only). Years 1 to 4 are interpolated at a constant yearly rate. |
| notice | The operating margin of year 5 is 16.4%. The 184 listed companies of 'Restaurant/Dining' in emerging markets earn 4.2% in aggregate. They are not small businesses, but a margin several times theirs needs a reason the plan can name. | Aswath Damodaran, NYU Stern, operating and net margins by industry, emerging markets, updated 2026-01-05 (see THIRD_PARTY.md). |
| context | First-year revenue in the central case is 11.5 times the reference for 'micro_food_and_accommodation' (40,899,869 COP/year). | Encuesta de Micronegocios (EMICRON) 2024, anexos, DANE, Sheet I.2, row "Alojamiento y servicios de comida": sales (H22) over number of micro-businesses (B22) (as of 2024-12-31). https://www.dane.gov.co/files/operaciones/EMICRON/anex-EMICRON-2024.xlsx Note: Mean, not median: total sales over the number of micro-businesses (up to 9 people, formal and informal), 2024 pesos. |

| Country parameter used | Value | Kind | Source or reasoning |
|---|---:|---|---|
| `expected_inflation` | 0.03 ratio per year | fact | Decreto de ajuste de avalúos catastrales para 2026 (quotes the letter of the board of the Banco de la República with the inflation target), Recitals: letter of the board of the Banco de la República. https://colaboracion.dnp.gov.co/CDT/Normatividad/3.%20Decreto%20Ajuste%20de%20avalu%CC%81os%20Catastrales%202026.pdf |
| `corporate_tax_rate` | 0.35 ratio | fact | Estatuto Tributario, artículo 240 (consolidated text), Article 240, first paragraph. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr010.html |
| `employer_cost_factor` | 1.3301 ratio | assumption | Employer charges and mandatory extra pay in Colombia: Código Sustantivo del Trabajo arts. 249 and 306; Ley 100 de 1993 art. 20; Ley 21 de 1982 art. 12; Decreto 1295 de 1994 art. 18; Estatuto Tributario art. 114-1, None. http://www.secretariasenado.gov.co/senado/basedoc/codigo_sustantivo_trabajo_pr008.html |
| `minimum_wage_monthly` | 1.7509e+06 COP/month | fact | Decreto 1469 de 2025, salario mínimo legal mensual para 2026, Article 1. https://cancilleria.gov.co/normograma/compilacion/docs/decreto_1469_2025.htm |
| `depreciation_years.computers` | 5 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Equipo de computación", 20%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `depreciation_years.furniture` | 10 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Muebles y enseres", 10%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `depreciation_years.machinery` | 10 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Maquinaria, equipos", 10%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `terminal_growth` | 0.03 ratio | assumption | Equal to expected inflation: after the horizon the business grows with prices and not in volume. |
<!-- END GENERATED: example-checks -->

Read together, the tables say more than the headline value does. The central
case is positive, but the result turns on one assumption, the share of the
segment won in the first year, and at the low end of the stated range the plan
loses money. The revenue it expects is many times what the average
micro-business of its sector sells, and its margin is well above that of listed
restaurant companies. None of that makes the plan wrong. It tells the
entrepreneur which claims a lender will ask about.

## 6. What changed from the 2016 workbook

`workshop_2016.py` reproduces the workbook's questionnaire exactly and is tested
against a recorded run of the workbook, including the 500 iterations it stored.
The model above departs from it in these points:

| 2016 workbook | This model | Why |
|---|---|---|
| The salary table is monthly and one month's payroll enters the yearly statement | Twelve months, times the employer cost factor | The statement is yearly |
| Social charges are salary divided by 0.7 for every country | A factor per country, built from its statutes | The charges differ by country |
| The number of units of each asset is asked and not used | Quantity times unit cost | The count is what was asked |
| Assets are bought once | Assets are replaced when their life ends; a perpetuity assumes a yearly reinvestment | A going concern cannot stop investing |
| Demand is drawn independently every year between two bounds | First-year penetration, then growth up to a ceiling | A business that sold a lot last year does not start from zero |
| A customer buys once a year | Purchases per customer is asked | Frequency is half of revenue |
| Prices are flat, salaries rise with inflation | One inflation assumption for prices and costs | Consistency |
| Distribution cost is revenue times an inflation spread | Asked as a share of revenue | It is a commercial term, not a macro variable |
| Communication cost is 10% of working capital or of the initial outlay | Asked as a monthly budget | Same reason |
| Other expenses are drawn between 1% and 5% of administrative payroll plus depreciation | Asked as monthly overheads | Rent and utilities are known, not random |
| The tax rate of later years adds a random 0 to 5 points | The statutory rate, constant | The rate is law, not noise |
| Segment sizes for the districts of one city | Asked, with its source | The engine is not a data platform |
| No loan when there is nothing to finance is not handled | A non-positive initial outlay takes no loan | A negative loan has no meaning |

The relationship presets of the workbook (which kind of customer or supplier
relationship implies which payment terms) are kept as an optional starting
point: `WorkingCapitalTerms.from_workshop_presets`.

## 7. Limits

- Penetration, ceiling and growth are the user's. The simulation shows what
  follows from them; it cannot tell whether they are right.
- Reference figures for sales are means, not medians, so they overstate the
  typical business. Listed companies are not small businesses.
- The discount rate is constant, while the loan is repaid over the horizon. The
  cost of capital of the later years is therefore understated a little.
- Losses are not carried forward to reduce later taxes, and simplified tax
  regimes are not modelled. Both make the plan look somewhat worse than it is.
- The plan is yearly. A cash shortfall inside a year, for instance in the first
  months, does not show.
- Capacity is whatever the user states. The engine does not derive it from the
  staff and the assets listed.
- One product, one price, one currency.
- Country files are read on a date and go stale. Each value carries its date.
