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

The wizard asks each question in the step of the canvas block it belongs to,
so the canvas and the plan are one set of answers: the blocks hold the words
(segments, propositions, channels, partners) and the plan's numbers sit under
them. The engine models one market, one unit price and one variable-cost share
for the whole business; with several segments or revenue streams the user
states their total and averages.

| Wizard step | Canvas block | Question | Line of the plan |
|---|---|---|---|
| 2 | Customer segments | How many people or businesses there are in all the segments served, and where that number comes from | Market size |
| 3 | Value proposition | Price of one unit and how uncertain it is; variable cost as a share of the price; how often a customer buys in a year | Revenue, variable cost |
| 4 | Channels | Commissions, delivery and payment fees as a share of revenue; monthly marketing budget | Distribution and communication costs |
| 5 | Customer relationships | The kind of relationship with each segment; share of sales on credit and days to collect (one set of terms for all sales) | Receivables |
| 6 | Revenue streams | Lowest and highest share of the market won in year 1, the ceiling, yearly growth | Units sold |
| 7 | Key resources | Assets (quantity, unit cost) and people (headcount, monthly salary) by area | Capital expenditure, depreciation, payroll |
| 7 | Key activities | Capacity in units a year; monthly administrative and other selling overheads | Cap on units; fixed costs |
| 7 | Key partners | Share of the variable cost bought on credit, days to pay, days of inventory | Payables, inventory |
| 8 | Cost structure | Not asked: listed from the answers above, before employer charges and inflation | Income statement |
| 8 | (not a canvas block) | Reference industry; calendar year of year 1; share of the initial outlay borrowed, loan rate, return the owners require | Checks; inflation and tax by year; loan table, discount rate |

Purchases from partners are part of the variable cost, and the share bought on
credit and the inventory days apply to the whole variable cost. The plan has no
line for fixed fees paid to partners: they go in the administrative or other
selling overheads. In step 5 each kind of relationship can fill in the payment
terms the 2016 workbook attached to it (personal and dedicated assistance,
self-service, automated service and communities); co-creation has no profile
there, so its terms are typed in.

The canvas board of the results page (`frontend/src/components/CanvasBoard.tsx`)
places each figure of the plan in the block this table gives it; Cost structure
also repeats the year-1 units, beside the break-even.

Everything is nominal and in the local currency. Year 1 is in the prices the
user states; from year 2 on, prices, salaries, overheads and the cost of
replacing assets grow with the inflation expected for each calendar year. Year 1
is the calendar year the questionnaire states (`first_year`) or, if it states
none, the year after the country data was reviewed; the output says which.

Taxes follow the country's rule for carrying losses forward: the losses of the
first years reduce the taxes of the later profitable ones, within the years,
cap and indexation the law sets.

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
  Each one carries its message in English and the figures of that message in
  `values` (rates and shares as ratios); the wizard writes the message in
  Spanish from those figures (`frontend/src/lib/checkMessages.ts`).
- **Ledger.** Every country parameter used, with its source or the reasoning
  behind it, and a mark on those the user overrode.
- **Business-model fit** (`metrics.business_model_fit`). A heuristic score from
  0 to 100, the mean of two parts from 0 to 1: the contribution margin (the
  share of the price left after variable and channel costs, with full marks
  from 50%, a threshold inherited from the earlier canvas rule, not a
  benchmark) and the coverage of fixed costs (year-1 units of the central case
  over the units needed to cover the year-1 fixed costs, at most 1). A plan
  with no margin per unit, or with no fixed costs at all, gets 0 for coverage.
  It does not use the discount rate, so a plan can score 100 and still have a
  negative net present value; it summarises the plan's own numbers and is not
  evidence from customers. The
  two other fits of the wizard (problem-solution and product-market) score
  what the canvas says and are computed in the browser.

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
| Country | Currency | Minimum wage, month | Corporate tax | Tax losses carried forward | Expected inflation by year, then long run | Latest inflation | Employer cost factor | Lives: buildings / machinery / furniture / vehicles / computers | Small-business loan rate | New firms alive at 5 years |
|---|---|---|---|---|---|---|---|---|---|---|
| Argentina | ARS | 406,400 | 25.0% | 5 years, indexed | 2026: 31.1%; 2027: 23.2%; 2028: 17.1%; then 17.1% (a) | 33.10% (Oct 2026) | 1.3433 (a) | 50 / 10 (a) / 10 (a) / 5 (a) / 3 (a) | n/a | no official figure found |
| Brazil | BRL | 1,621 | 34.0% (a) | no time limit, up to 30% of each year's profit | 2026: 5.2%; 2027: 5.3%; 2028: 4.0%; 2029: 4.0%; 2030: 4.0%; then 4.0% (a) | 4.82% (Nov 2026) | 1.4611 (a) | 25 / 10 / 10 / 5 / 5 | n/a | 37.3% |
| Chile | CLP | 553,553 | 27.0%; 2026: 27.0%; 2027: 25.5%; 2028: 24.0%; 2029: 23.0% | no time limit, indexed | 2026: 4.6%; 2027: 3.2%; 2028: 3.0%; then 3.0% | 4.80% (Nov 2026) | 1.0680 (a) | 50 / 15 / 7 / 7 / 6 | n/a | 49.4% |
| Colombia | COP | 1,750,905 | 35.0% | 12 years | 2026: 6.9%; 2027: 5.3%; 2028: 4.0%; then 3.3% | 6.62% (Nov 2026) | 1.3301 (a) | 45 / 10 / 10 / 10 / 5 | 22.58% | 33.5% |
| Mexico | MXN | 9,577.22 | 30.0% | 10 years, indexed | 2026: 4.0%; 2027: 3.9%; 2028: 3.8%; then 3.8% | 3.88% (Nov 2026) | 1.2924 (a) | 20 / 10 / 10 / 4 / 3.33 | n/a | 35.7% |
| Peru | PEN | 1,230 | 29.5% | 4 years | 2027: 3.0%; then 3.0% (a) | 6.27% (Nov 2026) | 1.3547 (a) | 20 / 10 / 10 / 5 / 4 | 19.23% | no official figure found |

(a) marks an assumption: a figure built or chosen by this project, with its reasoning in the country file. Everything else is a fact with source, locator and date in `data/countries/` and `data/sources/sources.yaml`. Country files reviewed on 2026-12-12, 2026-12-22.
<!-- END GENERATED: country-defaults -->

How to read these defaults:

- **Corporate tax** is the general rate. Every one of these countries has a
  simplified regime for small businesses with lower or different taxes; none is
  modelled. The general rate overstates the tax of a business that qualifies.
  Chile has legislated a rate that falls every year until 2029; it is applied
  year by year.
- **Tax losses carried forward** are the law's terms: how many years, whether
  only a share of each year's profit can be offset (Brazil, 30%), and whether
  the loss grows with inflation (Mexico, Argentina, Chile). Peru lets the
  taxpayer choose a second system; the one applied by default is used.
- **Expected inflation** is the expectation of the official survey of
  professional forecasters of each country for the years it covers (the
  central bank's survey; Brazil's Focus): the median where the source says so
  (Argentina, Brazil, Mexico); Chile's and Peru's tables do not say which
  statistic they show. It is not the central bank's target, which several of
  these countries are above today. After the last year a survey covers, the
  file uses a long-run horizon the survey itself publishes (Mexico, five to
  eight years ahead; Chile, 35 months) or else holds the last value the market
  expects, marked as an assumption. Argentina's market median falls from 30.4%
  in 2026 to 15.3% in 2028 and is held there: no market expectation beyond 2028
  is published, and the government's budget path (10% in 2028, 6% in 2029) is a
  policy assumption, not an expectation. Colombia's path is the median of the
  Banco de la República's monthly survey of December 2026 (6.86% for 2026, 5.31%
  for 2027, 4.00% for 2028, then 3.30%, the figure for December 2031); the bank's
  site blocks automated reading, so the figures were transcribed from its file by
  a research assistant and are to be checked against it. A questionnaire can replace any path with one
  rate (`inflation`).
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
| Revenue |  | 470,635,200 | 528,617,457 | 589,746,779 | 657,945,097 | 734,029,868 |
| Operating profit |  | 21,407,413 | 41,686,566 | 64,662,546 | 90,872,080 | 120,708,125 |
| Capital expenditure | 53,000,000 | 0 | 0 | 0 | 0 | 6,878,370 |
| Free cash flow | -46,528,766 | 20,612,075 | 33,836,796 | 48,868,382 | 66,013,018 | 67,389,000 |

| Central case | |
|---|---:|
| Net present value at the cost of capital (25.40%) | 185,466,664 |
| Present value of the owners' flows at their required return | 140,989,534 |
| Initial outlay (assets plus first-year working capital) | 46,528,766 |
| Largest cumulative cash shortfall | 46,528,766 |
| Year in which cumulative cash flow turns positive | 2 |
| Units to cover first-year fixed costs | 17,789 |
| Units sold in year 1 | 19,610 (54.5 a day) |
| Share of the value that comes after year 5 | 50.6% |
| Net present value weighted by the survival of new firms | 29,450,445 |
<!-- END GENERATED: example-central -->

<!-- BEGIN GENERATED: example-uncertainty -->
2,000 simulated cases, seed 2026. Amounts in COP.

| Net present value | |
|---|---:|
| 5th percentile | -149,677,373 |
| 25th percentile | 31,273,721 |
| Median | 208,115,996 |
| 75th percentile | 319,227,355 |
| 95th percentile | 381,158,424 |
| Mean | 167,226,215 |
| Share of cases with a positive value | 78.4% (95% interval 76.5% to 80.1%) |
| Share of cases in which the owners earn more than their required return | 76.6% |

| Driver, one at a time | Low | High | Net present value at low | at high |
|---|---:|---:|---:|---:|
| first-year penetration | 1.50% | 3.50% | -214,770,352 | 379,317,784 |
| yearly growth of customers | 0.0% | 20.0% | 31,450,507 | 292,291,875 |
| price | -10% | +10% | 101,018,197 | 269,821,640 |
| variable cost share | 40.5% | 49.5% | 261,013,937 | 109,919,391 |
| payroll | -10% | +10% | 226,785,394 | 144,147,934 |
| required return of the owners | 28.0% | 32.0% | 199,034,901 | 173,141,064 |
<!-- END GENERATED: example-uncertainty -->

<!-- BEGIN GENERATED: example-checks -->
| Level | Check | Reference |
|---|---|---|
| context | Prices and costs are indexed at 5.3% in 2027 and 3.3% in 2031. The latest twelve-month inflation in Colombia is 6.6%. | Boletín técnico, Índice de Precios al Consumidor, noviembre de 2026, DANE, Summary: twelve-month change of the consumer price index, November 2026 (as of 2026-11-30). https://www.dane.gov.co/files/operaciones/IPC/nov2026/bol-IPC-nov2026.pdf |
| context | The calendar year of year 1 was not stated, so it is taken as 2027, the year after the data for Colombia was reviewed (2026-12-22). Expected inflation follow that calendar; state `first_year` if the plan starts in another year. |  |
| context | The owners' required return (30.0%) is at or above the cost of equity of a diversified investor in Colombia (13.7% in COP, from unlevered beta 0.63 of 'Restaurant/Dining' and 3.8% average expected inflation). An owner whose wealth is concentrated in the business usually requires more. | Damodaran country risk premiums (July 2026 edition) and industry betas (January 2026 edition), see THIRD_PARTY.md. |
| context | The loan rate (32.0%) is at or above the published reference for small-business credit (22.6%). | Certificación del Interés Bancario Corriente, vigencia 1 a 30 de noviembre de 2026 (Resolución 1707 de 2026), Superintendencia Financiera de Colombia, Line "Crédito productivo rural" (as of 2026-11-01). https://www.superfinanciera.gov.co/publicaciones/10116308/superfinanciera-certifica-el-interes-bancario-corriente/ Note: Interés Bancario Corriente certified for 1 to 30 November 2026; it is replaced every month. This is the lowest of the productive-credit lines certified: larger productive credit 28.23%, urban productive credit 39.91% and urban popular productive credit 58.96%. A loan rate under it is below every one of them. |
| context | Covering the first-year fixed costs takes 17,790 units; the central case sells 19,610 in year 1 (54.5 per day over 360 days). |  |
| context | In Colombia, 34% of new firms are still operating after 5 years. Weighting every year's flow by the share of firms still alive gives a net present value of 29,450,445 COP, against 185,466,664 if the plan holds. | La supervivencia empresarial en Colombia, Confecámaras, First paragraph (as of 2022-12-31). https://confecamaras.org.co/estudio/la-supervivencia-empresarial-en-colombia/ Note: Firms registered in the chambers of commerce in 2017 that were active at the end of 2022 (formal firms only). Years 1 to 4 are interpolated at a constant yearly rate. |
| notice | The operating margin of year 5 is 16.4%. The 184 listed companies of 'Restaurant/Dining' in emerging markets earn 4.2% in aggregate. They are not small businesses, but a margin several times theirs needs a reason the plan can name. | Aswath Damodaran, NYU Stern, operating and net margins by industry, emerging markets, updated 2026-01-05 (see THIRD_PARTY.md). |
| context | First-year revenue in the central case is 11.5 times the reference for 'micro_food_and_accommodation' (40,899,869 COP/year). | Encuesta de Micronegocios (EMICRON) 2024, anexos, DANE, Sheet I.2, row "Alojamiento y servicios de comida": sales (H22) over number of micro-businesses (B22) (as of 2024-12-31). https://www.dane.gov.co/files/operaciones/EMICRON/anex-EMICRON-2024.xlsx Note: Mean, not median: total sales over the number of micro-businesses (up to 9 people, formal and informal), 2024 pesos. |

| Country parameter used | Value | Kind | Source or reasoning |
|---|---:|---|---|
| `expected_inflation_path.2027` | 0.0531 ratio per year, December on December | fact | Encuesta mensual de expectativas de analistas económicos (EME), diciembre de 2026, resultados de inflación (res_inf_dic2026.xlsx), Table of inflation results, "%Anual en dic./2027", median, December 2026 survey. https://www.banrep.gov.co/es/contenidos/encuestas-expectativas-economicas |
| `expected_inflation_path.2028` | 0.04 ratio per year, December on December | fact | Encuesta mensual de expectativas de analistas económicos (EME), diciembre de 2026, resultados de inflación (res_inf_dic2026.xlsx), Table of inflation results, "%Anual en dic./2028", median, December 2026 survey. https://www.banrep.gov.co/es/contenidos/encuestas-expectativas-economicas |
| `expected_inflation` | 0.033 ratio per year, December on December | fact | Encuesta mensual de expectativas de analistas económicos (EME), diciembre de 2026, resultados de inflación (res_inf_dic2026.xlsx), Table of inflation results, "%Anual en dic./2031", median, December 2026 survey. https://www.banrep.gov.co/es/contenidos/encuestas-expectativas-economicas |
| `corporate_tax_rate` | 0.35 ratio | fact | Estatuto Tributario, artículo 240 (consolidated text), Article 240, first paragraph. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr010.html |
| `tax_loss_carryforward` | 12 years (0 = no limit); 12 years | fact | Estatuto Tributario, artículo 147 (consolidated text), Article 147, first paragraph: losses offset against ordinary net income of the twelve following tax periods. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr006.html |
| `employer_cost_factor` | 1.3301 ratio | assumption | Employer charges and mandatory extra pay in Colombia: Código Sustantivo del Trabajo arts. 249 and 306; Ley 100 de 1993 art. 20; Ley 21 de 1982 art. 12; Decreto 1295 de 1994 art. 18; Estatuto Tributario art. 114-1. http://www.secretariasenado.gov.co/senado/basedoc/codigo_sustantivo_trabajo_pr008.html |
| `minimum_wage_monthly` | 1.7509e+06 COP/month | fact | Decreto 1469 de 2025, salario mínimo legal mensual para 2026, Article 1. https://cancilleria.gov.co/normograma/compilacion/docs/decreto_1469_2025.htm |
| `depreciation_years.computers` | 5 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Equipo de computación", 20%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `depreciation_years.furniture` | 10 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Muebles y enseres", 10%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `depreciation_years.machinery` | 10 years | fact | Estatuto Tributario, artículo 137 (consolidated text), Article 137, paragraph 1: "Maquinaria, equipos", 10%. http://www.secretariasenado.gov.co/senado/basedoc/estatuto_tributario_pr005.html |
| `terminal_growth` | 0.033 ratio | assumption | Equal to the expected inflation after the horizon: the business then grows with prices and not in volume. |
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
The model above departs from it in these points. The workbook's author confirmed
on 2026-11-30 that five of them are errors of the workbook rather than design
choices: the monthly payroll entered as a yearly expense, the asset count that
is asked and not used, the other selling expenses drawn within the
administrative bounds, the demand drawn independently every year, and prices
held flat while salaries rise with inflation.

| 2016 workbook | This model | Why |
|---|---|---|
| The salary table is monthly and one month's payroll enters the yearly statement | Twelve months, times the employer cost factor | The statement is yearly |
| Social charges are salary divided by 0.7 for every country | A factor per country, built from its statutes | The charges differ by country |
| The number of units of each asset is asked and not used | Quantity times unit cost | The count is what was asked |
| Assets are bought once | Assets are replaced when their life ends; a perpetuity assumes a yearly reinvestment | A going concern cannot stop investing |
| Demand is drawn independently every year between two bounds | First-year penetration, then growth up to a ceiling | A business that sold a lot last year does not start from zero |
| A customer buys once a year | Purchases per customer is asked | Frequency is half of revenue |
| Prices are flat, salaries rise with inflation | Prices and costs follow the same expected inflation, year by year | Consistency |
| A loss creates no tax credit | Losses are carried forward under each country's rule | That is the law in all six countries |
| Distribution cost is revenue times an inflation spread | Asked as a share of revenue | It is a commercial term, not a macro variable |
| Communication cost is 10% of working capital or of the initial outlay | Asked as a monthly budget | Same reason |
| Other expenses are drawn between 1% and 5% of administrative payroll plus depreciation | Asked as monthly overheads | Rent and utilities are known, not random |
| The tax rate of later years adds a random 0 to 5 points | The statutory rate, following a legislated schedule where one exists | The rate is law, not noise |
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
- The discount rate is constant, while the loan is repaid over the horizon and
  inflation changes from year to year. The cost of capital of the later years
  is therefore understated a little, and in Argentina, where expected inflation
  halves within the horizon, the required return the user states should be read
  as an average.
- Simplified tax regimes are not modelled, which makes the plan look somewhat
  worse than it is for a business that qualifies. Losses still unused at the end
  of the horizon are ignored.
- The plan is yearly. A cash shortfall inside a year, for instance in the first
  months, does not show.
- Capacity is whatever the user states. The engine does not derive it from the
  staff and the assets listed.
- One product, one price, one currency.
- Country files are read on a date and go stale. Each value carries its date.
