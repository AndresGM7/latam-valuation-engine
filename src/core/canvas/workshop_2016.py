"""The questionnaire of the 2016 workshop workbook, ported as it is.

The workbook asks about a business in the vocabulary of the canvas (segment,
price, resources, relationships, channels) and turns the answers into the
yearly inputs of the financial chain in `src/core/financiero/`. This module
reproduces that translation so that the port can be checked against a recorded
run of the workbook (`tests/integration/test_workshop_questionnaire_golden.py`).

It is lineage, not a recommendation. `questionnaire.py` holds the model this
project recommends; the differences are listed in `docs/methodology.md`.

Translation, for years t = 1..n (n = 5 in the workbook):

    demand_t     integer, uniform between trunc(market x p_min) and trunc(market x p_max),
                 drawn independently every year
    price_t      trunc of a triangular draw on [trunc(price x (1 - band)), price, trunc(price x (1 + band))]
    revenue_t    = demand_t x price_t
    variable_t   = trunc(price_t x variable cost share) x demand_t
    salaries_t   = sum over roles of headcount x minimum wage x multiple / 0.7, times the salary index_t
    index_t      = index_(t-1) x (1 + consumer inflation + 0.5 points x (t - 1)),  index_1 = 1
    depreciation = cost of the asset class / life, zero after the life, split by area shares
    capex        = sum of the costs of the asset classes
    distribution = revenue_t x margin_t  (direct: producer inflation_t; indirect: consumer + producer inflation_t)
    communication_1 = 10% of the year-1 net working capital (personal) or of the year-0 outlay (mass)
    communication_t = communication_1 x demand_t / demand_1
    other expenses_t  integer, uniform between 1% and 5% of year-1 administrative salaries plus depreciation
                      (the whole numbers inside those bounds; it is an error if there is none)
    tax rate_1   = the stated rate;  tax rate_t = stated rate + uniform(0, 5 points)  for t >= 2
    days         receivable, payable and inventory days: one integer draw each, used for every year

What the workbook does and a reader may not expect (kept here, changed in `questionnaire.py`).
The workbook's author confirmed on 2026-11-30 that points 1 to 5 are errors of
the workbook, not design choices:

1. The salary table is monthly, and the income statement takes one month's
   payroll as the expense of the year.
2. The number of units of each asset class is asked and never used: the cost
   column is the cost of the class, and a class with zero units still counts.
3. Other selling expenses are drawn inside the bounds computed for
   administrative expenses.
4. Demand is drawn independently every year, with no ramp-up and no persistence.
5. Prices are not indexed to inflation; salaries are.
6. The cost of personal communication is a share of net working capital, which
   can be negative.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from ..financiero import PlanInputs, WorkingCapitalPolicy, working_capital

AREAS = ("production", "admin", "sales")


def _trunc(value: float) -> int:
    """Excel's TRUNC: the value is first rounded to 15 significant digits, so 16131.999999999998 gives 16132."""
    return math.trunc(float(f"{value:.15g}"))


@dataclass(frozen=True)
class RelationTerms:
    """Credit terms the workbook attaches to a kind of relationship."""

    min_days: int
    max_days: int
    share: float


@dataclass(frozen=True)
class WorkshopTables:
    """Lookup tables of the workbook (sheets `Patrones-CANVAS`, `KTNO` and `Canales`)."""

    salary_multiples: Mapping[str, float]
    salary_burden_divisor: float
    depreciation_years: Mapping[str, int]
    customer_relations: Mapping[str, RelationTerms]
    supplier_relations: Mapping[str, RelationTerms]
    inventory_days: Mapping[str, tuple[int, int]]
    consumer_inflation: float
    consumer_inflation_step: float
    producer_inflation: float
    producer_inflation_step: float
    price_band: float
    other_expense_band: tuple[float, float]
    tax_rate_jitter: float
    communication_share: float


_RELATIONS = {
    "personal": RelationTerms(20, 30, 0.6),
    "dedicated_personal": RelationTerms(15, 60, 0.5),
    "self_service": RelationTerms(1, 5, 0.3),
    "automated": RelationTerms(1, 4, 0.15),
    "communities": RelationTerms(1, 10, 0.15),
}

WORKSHOP_2016_TABLES = WorkshopTables(
    # Monthly salary as a multiple of the minimum wage, by education and years of experience.
    salary_multiples={
        "operator": 1.0,
        "technician_no_experience": 1.153086355289838,
        "technician_under_2_years": 1.1849956632349656,
        "technician_over_2_years": 1.4649273192990395,
        "technologist_no_experience": 1.4214146266465928,
        "technologist_under_2_years": 1.9290627075918045,
        "technologist_over_2_years": 2.435260365448601,
        "professional_no_experience": 2.45556628868641,
        "professional_under_2_years": 3.022681716256632,
        "professional_over_2_years": 3.940799531223258,
        "specialist_no_experience": 3.58254502838478,
        "specialist_under_2_years": 4.478906497025182,
        "specialist_over_2_years": 5.015563039738692,
        "master_no_experience": 4.657308536900214,
        "master_under_2_years": 5.375267965665585,
        "master_over_2_years": 6.270179011217572,
    },
    salary_burden_divisor=0.7,
    # The panel labels the third class "Bienes inmuebles"; its ten-year life is that of furniture.
    depreciation_years={"buildings": 20, "machinery": 10, "furniture": 10, "vehicles": 5, "computers": 3},
    customer_relations=_RELATIONS,
    supplier_relations=_RELATIONS,
    inventory_days={"very_frequent": (1, 10), "fairly_frequent": (10, 20), "infrequent": (10, 30)},
    # Averages of the 15 monthly readings (January 2015 to March 2016) kept in the sheet `Canales`.
    consumer_inflation=0.055220000000000005,
    consumer_inflation_step=0.005,
    producer_inflation=0.004120671114780684,
    producer_inflation_step=0.001,
    price_band=0.15,
    other_expense_band=(0.01, 0.05),
    tax_rate_jitter=0.05,
    communication_share=0.1,
)


@dataclass(frozen=True)
class WorkshopAsset:
    """One asset class of the panel. `count` is asked by the panel and used by no formula."""

    asset_class: str
    cost: float
    count: int = 1


@dataclass(frozen=True)
class WorkshopRole:
    profile: str
    headcount: int


@dataclass(frozen=True)
class WorkshopAnswers:
    """The answers of the workbook's panel. Amounts share one currency unit."""

    target_market: int
    penetration_min: float
    penetration_max: float
    price: float
    variable_cost_share: float
    assets: Sequence[WorkshopAsset]
    asset_shares: tuple[float, float, float]
    staff: Mapping[str, Sequence[WorkshopRole]]
    minimum_wage: float
    customer_relation: str
    supplier_relation: str
    inventory_rotation: str
    distribution: str
    communication: str
    tax_rate: float
    debt_share: float
    loan_rate: float
    cost_of_equity: float
    terminal_growth: float = 0.03
    years: int = 5
    tables: WorkshopTables = field(default=WORKSHOP_2016_TABLES, repr=False)

    def __post_init__(self) -> None:
        t = self.tables
        if not 0 <= self.penetration_min <= self.penetration_max <= 1:
            raise ValueError("penetration must satisfy 0 <= min <= max <= 1")
        if self.target_market < 0 or self.price <= 0 or self.minimum_wage <= 0:
            raise ValueError("target market must not be negative; price and minimum wage must be positive")
        if not 0 <= self.variable_cost_share <= 1:
            raise ValueError("variable cost share must be between 0 and 1")
        if abs(sum(self.asset_shares) - 1.0) > 1e-9 or min(self.asset_shares) < 0:
            raise ValueError("asset shares (production, admin, sales) must be non-negative and add up to 1")
        if set(self.staff) - set(AREAS):
            raise ValueError(f"staff areas must be among {AREAS}")
        for asset in self.assets:
            if asset.asset_class not in t.depreciation_years:
                raise ValueError(f"unknown asset class {asset.asset_class!r}")
        for roles in self.staff.values():
            for role in roles:
                if role.profile not in t.salary_multiples:
                    raise ValueError(f"unknown staff profile {role.profile!r}")
                if role.headcount < 0:
                    raise ValueError("headcount must not be negative")
        if self.customer_relation not in t.customer_relations:
            raise ValueError(f"unknown customer relation {self.customer_relation!r}")
        if self.supplier_relation not in t.supplier_relations:
            raise ValueError(f"unknown supplier relation {self.supplier_relation!r}")
        if self.inventory_rotation not in t.inventory_days:
            raise ValueError(f"unknown inventory rotation {self.inventory_rotation!r}")
        if self.distribution not in ("direct", "indirect"):
            raise ValueError("distribution must be 'direct' or 'indirect'")
        if self.communication not in ("personal", "mass"):
            raise ValueError("communication must be 'personal' or 'mass'")
        if self.years < 1:
            raise ValueError("years must be at least 1")


@dataclass(frozen=True)
class WorkshopDraws:
    """One realisation of the random cells of the workbook."""

    demand: Sequence[int]
    price: Sequence[float]
    tax_rate: Sequence[float]
    receivable_days: int
    payable_days: int
    inventory_days: int
    other_admin_expenses: Sequence[float]
    other_sales_expenses: Sequence[float]


@dataclass(frozen=True)
class WorkshopBounds:
    """The ranges the random cells are drawn from, as the workbook computes them."""

    demand: tuple[int, int]
    price: tuple[int, float, int]
    other_expenses: tuple[float, float]
    receivable_days: tuple[int, int]
    payable_days: tuple[int, int]
    inventory_days: tuple[int, int]


def monthly_payroll(answers: WorkshopAnswers) -> dict[str, float]:
    """Monthly cost of the staff of each area, social charges included (salary / 0.7)."""
    t = answers.tables
    return {
        area: sum(
            role.headcount * answers.minimum_wage * t.salary_multiples[role.profile] / t.salary_burden_divisor
            for role in answers.staff.get(area, ())
        )
        for area in AREAS
    }


def salary_index(answers: WorkshopAnswers) -> list[float]:
    """Cumulative index applied to the first-year salaries; inflation rises half a point a year."""
    t = answers.tables
    index = [1.0]
    for k in range(1, answers.years):
        index.append(index[-1] * (1.0 + t.consumer_inflation + t.consumer_inflation_step * k))
    return index


def channel_margin(answers: WorkshopAnswers) -> list[float]:
    """Distribution cost as a share of revenue, by year."""
    t = answers.tables
    producer = [t.producer_inflation + t.producer_inflation_step * (k + 1) for k in range(answers.years)]
    if answers.distribution == "direct":
        return producer
    consumer = [t.consumer_inflation + t.consumer_inflation_step * k for k in range(answers.years)]
    return [c + p for c, p in zip(consumer, producer, strict=True)]


def depreciation_by_year(answers: WorkshopAnswers) -> list[float]:
    """Straight-line depreciation of all classes; a class stops when its life ends."""
    t = answers.tables
    return [
        sum(a.cost / t.depreciation_years[a.asset_class] for a in answers.assets if year <= t.depreciation_years[a.asset_class])
        for year in range(1, answers.years + 1)
    ]


def initial_capex(answers: WorkshopAnswers) -> float:
    return float(sum(a.cost for a in answers.assets))


def draw_bounds(answers: WorkshopAnswers) -> WorkshopBounds:
    t = answers.tables
    payroll = monthly_payroll(answers)
    base = payroll["admin"] + depreciation_by_year(answers)[0] * answers.asset_shares[1]
    customer = t.customer_relations[answers.customer_relation]
    supplier = t.supplier_relations[answers.supplier_relation]
    return WorkshopBounds(
        demand=(
            _trunc(answers.target_market * answers.penetration_min),
            _trunc(answers.target_market * answers.penetration_max),
        ),
        price=(
            _trunc(answers.price * (1.0 - t.price_band)),
            answers.price,
            _trunc(answers.price * (1.0 + t.price_band)),
        ),
        other_expenses=(base * t.other_expense_band[0], base * t.other_expense_band[1]),
        receivable_days=(customer.min_days, customer.max_days),
        payable_days=(supplier.min_days, supplier.max_days),
        inventory_days=t.inventory_days[answers.inventory_rotation],
    )


def workshop_plan_inputs(answers: WorkshopAnswers, draws: WorkshopDraws) -> PlanInputs:
    """Turn the answers and one realisation of the random cells into the inputs of the financial chain."""
    t = answers.tables
    n = answers.years
    yearly = (draws.demand, draws.price, draws.tax_rate, draws.other_admin_expenses, draws.other_sales_expenses)
    if any(len(series) != n for series in yearly):
        raise ValueError(f"every yearly draw must have {n} values")

    revenue = [float(d * p) for d, p in zip(draws.demand, draws.price, strict=True)]
    variable_cost = [
        float(_trunc(p * answers.variable_cost_share) * d) for d, p in zip(draws.demand, draws.price, strict=True)
    ]

    payroll = monthly_payroll(answers)
    index = salary_index(answers)
    depreciation = depreciation_by_year(answers)
    production_share, admin_share, sales_share = answers.asset_shares

    policy = WorkingCapitalPolicy(
        receivable_days=draws.receivable_days,
        receivable_share=t.customer_relations[answers.customer_relation].share,
        inventory_days=draws.inventory_days,
        payable_days=draws.payable_days,
        payable_share=t.supplier_relations[answers.supplier_relation].share,
    )
    capex = initial_capex(answers)
    first_year_working_capital = working_capital(revenue, variable_cost, policy).increments[0]
    if answers.communication == "personal":
        communication_first = t.communication_share * first_year_working_capital
    else:
        communication_first = t.communication_share * (capex + first_year_working_capital)
    if draws.demand[0] == 0:
        raise ValueError("the first-year demand is zero, so communication cost cannot be scaled")
    communication = [communication_first * d / draws.demand[0] for d in draws.demand]

    return PlanInputs(
        revenue=revenue,
        variable_cost=variable_cost,
        production_salaries=[payroll["production"] * i for i in index],
        production_depreciation=[d * production_share for d in depreciation],
        admin_salaries=[payroll["admin"] * i for i in index],
        admin_depreciation=[d * admin_share for d in depreciation],
        other_admin_expenses=[float(x) for x in draws.other_admin_expenses],
        sales_salaries=[payroll["sales"] * i for i in index],
        distribution_channels=[r * m for r, m in zip(revenue, channel_margin(answers), strict=True)],
        communication_channels=communication,
        sales_depreciation=[d * sales_share for d in depreciation],
        other_sales_expenses=[float(x) for x in draws.other_sales_expenses],
        tax_rate=[float(x) for x in draws.tax_rate],
        working_capital_policy=policy,
        initial_capex=capex,
        debt_share=answers.debt_share,
        loan_rate=answers.loan_rate,
        cost_of_equity=answers.cost_of_equity,
        terminal_growth=answers.terminal_growth,
    )


def sample_workshop_draws(answers: WorkshopAnswers, rng: np.random.Generator) -> WorkshopDraws:
    """Draw the random cells once, with the distributions the workbook uses."""
    n = answers.years
    bounds = draw_bounds(answers)
    low, mode, high = bounds.price
    expense_low, expense_high = math.ceil(bounds.other_expenses[0]), math.floor(bounds.other_expenses[1])
    if bounds.demand[0] < 1:
        # The workbook scales communication cost by demand over first-year demand: zero divides by zero.
        raise ValueError("the lowest possible demand is zero: target market x minimum penetration is below 1")
    if expense_low > expense_high:
        raise ValueError(
            f"there is no whole number between the bounds of other expenses ({bounds.other_expenses[0]:g} and "
            f"{bounds.other_expenses[1]:g}): administrative payroll plus depreciation is too small"
        )

    def integers(lo: int, hi: int, size: int | None = None):
        return rng.integers(lo, hi, size=size, endpoint=True)

    if low < high:
        price = [float(_trunc(x)) for x in rng.triangular(low, mode, high, size=n)]
    else:
        price = [float(mode)] * n
    return WorkshopDraws(
        demand=[int(x) for x in integers(bounds.demand[0], bounds.demand[1], n)],
        price=price,
        tax_rate=[answers.tax_rate] + [
            answers.tax_rate + float(u) * answers.tables.tax_rate_jitter for u in rng.random(n - 1)
        ],
        receivable_days=int(integers(*bounds.receivable_days)),
        payable_days=int(integers(*bounds.payable_days)),
        inventory_days=int(integers(*bounds.inventory_days)),
        other_admin_expenses=[float(x) for x in integers(expense_low, expense_high, n)],
        other_sales_expenses=[float(x) for x in integers(expense_low, expense_high, n)],
    )
