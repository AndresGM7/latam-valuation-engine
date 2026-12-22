"""From answers about a business model to the inputs of a financial plan.

The questionnaire asks what an entrepreneur can answer (who buys, how many
could buy, what it sells for, whom it needs to hire, what it has to own, how it
gets paid) and turns that into the yearly lines of the financial chain in
`src/core/financiero/`. It descends from the 2016 workshop workbook
(`workshop_2016.py` is the faithful port); this is the model the project
recommends, and it differs from the workbook where the workbook is not
defensible. The differences are listed in `docs/methodology.md`.

Everything is nominal and in the local currency. Years t = 1..n, where year t
falls in calendar year first_year + t - 1 and inflation_t is the expected
inflation of that calendar year:

    index_1      = 1                                          year 1 is in the prices stated
    index_t      = index_(t-1) x (1 + inflation_t)
    customers_1  = segment x penetration_1
    customers_t  = min(customers_(t-1) x (1 + growth_t), segment x ceiling)
    units_t      = min(customers_t x purchases per customer, capacity)
    price_t      = price x index_t x price factor_t
    revenue_t    = units_t x price_t
    variable_t   = revenue_t x variable cost share
    payroll_t    = sum of headcount x monthly salary x 12 x employer cost factor, x index_t
    overheads_t  = monthly amounts x 12 x index_t
    distribution = revenue_t x distribution cost share

Assets are bought in year 0 at quantity x unit cost, depreciated on a straight
line over their life and replaced, at their cost times index_t, in the year t
their life ends. The perpetuity assumes a yearly reinvestment equal to the
replacement cost of all assets in year-n prices spread over their lives.

Taxes follow the country's rule for carrying losses forward, when its file has
one: the losses of early years reduce the taxes of later profitable years.

What is uncertain is drawn at random in a simulation (`Draws`): the first-year
penetration (uniform between the stated bounds, once per iteration), the yearly
growth of customers and the yearly price factor (triangular), and the days of
receivables, payables and inventory (integers between the stated bounds, once
per iteration). `central_draws` gives the single case in the middle.

Penetration, its ceiling and growth are the user's assumptions. No default is
offered for them: the share of a market that a new business wins is not a
quantity anyone publishes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from ..financiero import LossCarryforward, PlanInputs, WorkingCapitalPolicy
from .country import ASSET_CLASSES, CountryPack
from .workshop_2016 import WORKSHOP_2016_TABLES

# Upper bounds keep the arithmetic finite and the work of one request small; they are far above any real
# small business.
MAX_AMOUNT = 1e15
MAX_COUNT = 10_000_000_000
MAX_ITEMS = 50
MAX_TEXT = 500

Area = Literal["production", "admin", "sales"]
AssetClass = Literal["buildings", "machinery", "furniture", "vehicles", "computers"]
AREAS: tuple[Area, ...] = ("production", "admin", "sales")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Market(_Model):
    """Customer segment and how much of it the business expects to win."""

    segment_size: int = Field(
        ..., gt=0, le=MAX_COUNT, description="People, households or businesses in the target segment"
    )
    segment_source: str = Field(
        ..., min_length=3, max_length=MAX_TEXT, description="Where the segment size comes from"
    )
    penetration_year1_min: float = Field(..., ge=0, le=1, description="Lowest share of the segment buying in year 1")
    penetration_year1_max: float = Field(..., ge=0, le=1, description="Highest share of the segment buying in year 1")
    penetration_ceiling: float = Field(..., gt=0, le=1, description="Share of the segment never exceeded in the horizon")
    yearly_growth_min: float = Field(..., gt=-1, le=10, description="Lowest yearly growth of customers after year 1")
    yearly_growth_mode: float = Field(
        ..., gt=-1, le=10, description="Most likely yearly growth of customers after year 1"
    )
    yearly_growth_max: float = Field(..., gt=-1, le=10, description="Highest yearly growth of customers after year 1")
    purchases_per_customer_per_year: float = Field(
        1.0, gt=0, le=1e6, description="Units bought by one customer in a year"
    )
    capacity_units_per_year: float | None = Field(
        None, gt=0, le=MAX_AMOUNT, description="Most units the business can deliver in a year"
    )
    seasonality: list[StrictFloat] | None = Field(
        None,
        description=(
            "Relative weight of each calendar month (January first) in the sales of a year. Only the ratios "
            "matter: 2 against 1 means twice the sales before prices rise inside the year. It spreads a year's "
            "sales over its months; it does not change the year's total. Default: every month alike"
        ),
    )

    @model_validator(mode="after")
    def _seasonality_is_usable(self) -> Market:
        weights = self.seasonality
        if weights is None:
            return self
        if len(weights) != 12:
            raise ValueError("seasonality needs 12 weights, January first")
        if any(not math.isfinite(w) or w < 0 or w > 1e6 for w in weights):
            raise ValueError("seasonality weights must be finite numbers from 0 to 1,000,000")
        if sum(weights) <= 0:
            raise ValueError("seasonality needs at least one month with a weight above zero")
        return self

    @model_validator(mode="after")
    def _ordered(self) -> Market:
        if self.penetration_year1_min > self.penetration_year1_max:
            raise ValueError("penetration_year1_min must not exceed penetration_year1_max")
        if self.penetration_year1_max > self.penetration_ceiling:
            raise ValueError("penetration_year1_max must not exceed penetration_ceiling")
        if not self.yearly_growth_min <= self.yearly_growth_mode <= self.yearly_growth_max:
            raise ValueError("yearly growth must satisfy min <= mode <= max")
        return self


class Offer(_Model):
    """Value proposition in numbers: what one unit sells for and what it costs to deliver."""

    price: float = Field(..., gt=0, le=MAX_AMOUNT, description="Price of one unit in year 1, net of sales taxes")
    price_uncertainty: float = Field(0.15, ge=0, lt=1, description="Half-width of the yearly price band (0.15 = +/-15%)")
    variable_cost_share: float = Field(..., ge=0, le=1, description="Variable cost of one unit as a share of its price")


class Asset(_Model):
    """A key resource the business has to own."""

    name: str = Field(..., min_length=1, max_length=MAX_TEXT)
    asset_class: AssetClass
    area: Area = "production"
    quantity: int = Field(..., ge=0, le=1_000_000)
    unit_cost: float = Field(..., ge=0, le=MAX_AMOUNT, description="Cost of one unit today")
    useful_life_years: int | None = Field(None, gt=0, le=100, description="Overrides the country default for the class")

    @property
    def cost(self) -> float:
        return self.quantity * self.unit_cost


class Role(_Model):
    """People the business has to pay. The salary is the gross monthly salary agreed with the employee."""

    title: str = Field(..., min_length=1, max_length=MAX_TEXT)
    area: Area
    headcount: int = Field(..., ge=0, le=1_000_000)
    monthly_salary: float = Field(..., gt=0, le=MAX_AMOUNT)


class Overheads(_Model):
    """Recurring costs that do not depend on what is sold, and the cost of the channels."""

    admin_monthly: float = Field(
        0.0, ge=0, le=MAX_AMOUNT, description="Rent, utilities, accounting, software and similar, per month"
    )
    sales_monthly: float = Field(0.0, ge=0, le=MAX_AMOUNT, description="Other selling costs per month")
    marketing_monthly: float = Field(0.0, ge=0, le=MAX_AMOUNT, description="Advertising and communication per month")
    distribution_cost_share: float = Field(
        0.0, ge=0, lt=1, description="Commissions, delivery and payment fees as a share of revenue"
    )


class WorkingCapitalTerms(_Model):
    """How the business gets paid, pays and stocks. Day ranges are (lowest, highest)."""

    credit_sales_share: float = Field(..., ge=0, le=1, description="Share of revenue sold on credit")
    receivable_days: tuple[int, int]
    credit_purchases_share: float = Field(..., ge=0, le=1, description="Share of variable cost bought on credit")
    payable_days: tuple[int, int]
    inventory_days: tuple[int, int]

    @model_validator(mode="after")
    def _ranges(self) -> WorkingCapitalTerms:
        for name in ("receivable_days", "payable_days", "inventory_days"):
            low, high = getattr(self, name)
            if not 0 <= low <= high <= 360:
                raise ValueError(f"{name} must satisfy 0 <= lowest <= highest <= 360")
        return self

    @classmethod
    def from_workshop_presets(
        cls, customer_relation: str, supplier_relation: str, inventory_rotation: str
    ) -> WorkingCapitalTerms:
        """Terms the 2016 workshop attached to each kind of customer and supplier relationship.

        They are the workshop author's presets, not measurements. Use them as a
        starting point when the entrepreneur cannot yet state days.
        """
        t = WORKSHOP_2016_TABLES
        customer, supplier = t.customer_relations[customer_relation], t.supplier_relations[supplier_relation]
        return cls(
            credit_sales_share=customer.share,
            receivable_days=(customer.min_days, customer.max_days),
            credit_purchases_share=supplier.share,
            payable_days=(supplier.min_days, supplier.max_days),
            inventory_days=t.inventory_days[inventory_rotation],
        )


class Financing(_Model):
    debt_share: float = Field(..., ge=0, lt=1, description="Share of the initial outlay financed with a loan")
    loan_rate: float = Field(..., ge=0, lt=5, description="Effective annual rate of the loan, nominal, local currency")
    required_return: float = Field(
        ..., gt=0, lt=5, description="Yearly return the owners require, nominal, local currency"
    )


class Questionnaire(_Model):
    """Answers of one business. Money is in the currency of `country`, in today's prices."""

    business_name: str = Field(..., min_length=1, max_length=MAX_TEXT)
    country: str = Field(..., min_length=2, max_length=2, description="ISO 3166-1 alpha-2 code with a country pack")
    horizon_years: int = Field(5, ge=3, le=10)
    first_year: int | None = Field(
        None, ge=2000, le=2100,
        description="Calendar year of year 1; default: the year after the country data was reviewed",
    )
    start_month: StrictInt = Field(
        1, ge=1, le=12, description="Calendar month in which year 1 starts (1 = January); places the seasonality"
    )
    market: Market
    offer: Offer
    assets: list[Asset] = Field(default_factory=list, max_length=MAX_ITEMS)
    staff: list[Role] = Field(default_factory=list, max_length=MAX_ITEMS)
    overheads: Overheads = Overheads()
    working_capital: WorkingCapitalTerms
    financing: Financing
    industry: str | None = Field(
        None, max_length=MAX_TEXT, description="Damodaran industry name, used only for reference checks"
    )
    reference_sector: str | None = Field(
        None, max_length=MAX_TEXT, description="Key of the country's sales-per-business reference to compare first-year revenue with"
    )
    inflation: float | None = Field(
        None, gt=-0.5, lt=5, description="One rate for every year, replacing the country's expected inflation path"
    )
    tax_rate: float | None = Field(None, ge=0, lt=1, description="Overrides the country's corporate tax rate")
    employer_cost_factor: float | None = Field(None, ge=1, lt=3, description="Overrides the country's factor")
    terminal_growth: float | None = Field(
        None, gt=-0.5, lt=5,
        description="Growth after the horizon; default: the expected inflation after the horizon (no real growth)",
    )


@dataclass(frozen=True)
class Assumptions:
    """The country parameters actually used, after the questionnaire's overrides."""

    first_year: int
    inflation_rates: list[float]
    tax_rates: list[float]
    employer_cost_factor: float
    terminal_growth: float
    useful_life: dict[str, int]
    loss_carryforward: LossCarryforward | None

    @property
    def tax_rate(self) -> float:
        """Rate of year 1, the one the cost of capital uses."""
        return self.tax_rates[0]

    @property
    def average_inflation(self) -> float:
        """Geometric mean of the expected inflation over the projected years."""
        product = math.prod(1.0 + r for r in self.inflation_rates)
        return product ** (1.0 / len(self.inflation_rates)) - 1.0

    def price_index(self) -> list[float]:
        """index_1 = 1 and index_t = index_(t-1) x (1 + inflation_t)."""
        index = [1.0]
        for rate in self.inflation_rates[1:]:
            index.append(index[-1] * (1.0 + rate))
        return index


def resolve_assumptions(q: Questionnaire, pack: CountryPack, inflation_shift: float = 0.0) -> Assumptions:
    """The country's parameters after the overrides; `inflation_shift` adds points of inflation to every year."""
    n = q.horizon_years
    first_year = pack.default_first_year if q.first_year is None else q.first_year
    if q.inflation is None:
        inflation_rates = pack.inflation_rates(first_year, n)
        after_horizon = pack.inflation_datum(first_year + n)[1].value
    else:
        inflation_rates, after_horizon = [q.inflation] * n, q.inflation
    if inflation_shift:
        inflation_rates = [r + inflation_shift for r in inflation_rates]
        after_horizon += inflation_shift
        if any(r <= -1.0 for r in inflation_rates):
            raise ValueError("the shifted inflation must stay above -100% in every year")
    rule = pack.tax_loss_carryforward
    return Assumptions(
        first_year=first_year,
        inflation_rates=inflation_rates,
        tax_rates=pack.tax_rates(first_year, n) if q.tax_rate is None else [q.tax_rate] * n,
        employer_cost_factor=(
            pack.employer_cost_factor.value if q.employer_cost_factor is None else q.employer_cost_factor
        ),
        terminal_growth=after_horizon if q.terminal_growth is None else q.terminal_growth,
        # Whole years, rounded up: a life from a tax ceiling must not deduct more than the ceiling allows.
        useful_life={c: math.ceil(pack.depreciation_years[c].value - 1e-9) for c in ASSET_CLASSES},
        loss_carryforward=None if rule is None else rule.rule(),
    )


@dataclass(frozen=True)
class Draws:
    """One realisation of what the questionnaire leaves uncertain."""

    penetration_year1: float
    growth: Sequence[float]
    price_factor: Sequence[float]
    receivable_days: int
    payable_days: int
    inventory_days: int


def central_draws(q: Questionnaire) -> Draws:
    """The case in the middle: midpoint penetration and days, most likely growth, stated price."""
    m, w, n = q.market, q.working_capital, q.horizon_years

    def middle(bounds: tuple[int, int]) -> int:
        return int(round((bounds[0] + bounds[1]) / 2))

    return Draws(
        penetration_year1=(m.penetration_year1_min + m.penetration_year1_max) / 2,
        growth=[m.yearly_growth_mode] * (n - 1),
        price_factor=[1.0] * n,
        receivable_days=middle(w.receivable_days),
        payable_days=middle(w.payable_days),
        inventory_days=middle(w.inventory_days),
    )


def sample_draws(q: Questionnaire, rng: np.random.Generator) -> Draws:
    m, w, n = q.market, q.working_capital, q.horizon_years
    band = q.offer.price_uncertainty

    def triangular(low: float, mode: float, high: float, size: int) -> list[float]:
        if low == high:
            return [mode] * size
        return [float(x) for x in rng.triangular(low, mode, high, size=size)]

    def days(bounds: tuple[int, int]) -> int:
        return int(rng.integers(bounds[0], bounds[1], endpoint=True))

    return Draws(
        penetration_year1=float(rng.uniform(m.penetration_year1_min, m.penetration_year1_max)),
        growth=triangular(m.yearly_growth_min, m.yearly_growth_mode, m.yearly_growth_max, n - 1),
        price_factor=triangular(1.0 - band, 1.0, 1.0 + band, n),
        receivable_days=days(w.receivable_days),
        payable_days=days(w.payable_days),
        inventory_days=days(w.inventory_days),
    )


def units_sold(q: Questionnaire, draws: Draws) -> list[float]:
    """Units per year: customers grow from the first-year penetration up to the ceiling; capacity caps units."""
    m = q.market
    ceiling = m.segment_size * m.penetration_ceiling
    customers = [min(m.segment_size * draws.penetration_year1, ceiling)]
    for growth in draws.growth:
        customers.append(min(customers[-1] * (1.0 + growth), ceiling))
    units = [c * m.purchases_per_customer_per_year for c in customers]
    if m.capacity_units_per_year is not None:
        units = [min(u, m.capacity_units_per_year) for u in units]
    return units


@dataclass(frozen=True)
class AssetSchedule:
    """Depreciation by area and year, replacements by year, and the reinvestment a perpetuity needs."""

    initial_capex: float
    depreciation: dict[str, list[float]]
    replacements: list[float]
    terminal_capex: float


def asset_schedule(q: Questionnaire, a: Assumptions) -> AssetSchedule:
    n = q.horizon_years
    depreciation = {area: [0.0] * n for area in AREAS}
    replacements = [0.0] * n
    terminal = 0.0
    index = a.price_index()
    for asset in q.assets:
        life = asset.useful_life_years or a.useful_life[asset.asset_class]
        basis = asset.cost
        for year in range(1, n + 1):
            depreciation[asset.area][year - 1] += basis / life
            if year % life == 0:
                # The life ends this year: buy the replacement at the prices of this year.
                basis = asset.cost * index[year - 1]
                replacements[year - 1] += basis
        terminal += asset.cost * index[-1] / life
    return AssetSchedule(
        initial_capex=float(sum(asset.cost for asset in q.assets)),
        depreciation=depreciation,
        replacements=replacements,
        terminal_capex=terminal,
    )


def annual_payroll(q: Questionnaire, a: Assumptions) -> dict[str, float]:
    """First-year cost of the staff of each area, employer charges included."""
    return {
        area: sum(r.headcount * r.monthly_salary for r in q.staff if r.area == area) * 12.0 * a.employer_cost_factor
        for area in AREAS
    }


def plan_inputs(q: Questionnaire, pack: CountryPack, draws: Draws, inflation_shift: float = 0.0) -> PlanInputs:
    """Turn the answers and one realisation of the uncertain quantities into the inputs of the chain."""
    n = q.horizon_years
    if len(draws.growth) != n - 1 or len(draws.price_factor) != n:
        raise ValueError(f"draws need {n - 1} growth rates and {n} price factors")
    a = resolve_assumptions(q, pack, inflation_shift)
    index = a.price_index()

    units = units_sold(q, draws)
    price = [q.offer.price * i * f for i, f in zip(index, draws.price_factor, strict=True)]
    revenue = [u * p for u, p in zip(units, price, strict=True)]
    payroll = annual_payroll(q, a)
    assets = asset_schedule(q, a)
    o, w = q.overheads, q.working_capital

    def indexed(amount: float) -> list[float]:
        return [amount * i for i in index]

    return PlanInputs(
        revenue=revenue,
        variable_cost=[r * q.offer.variable_cost_share for r in revenue],
        production_salaries=indexed(payroll["production"]),
        production_depreciation=assets.depreciation["production"],
        admin_salaries=indexed(payroll["admin"]),
        admin_depreciation=assets.depreciation["admin"],
        other_admin_expenses=indexed(o.admin_monthly * 12.0),
        sales_salaries=indexed(payroll["sales"]),
        distribution_channels=[r * o.distribution_cost_share for r in revenue],
        communication_channels=indexed(o.marketing_monthly * 12.0),
        sales_depreciation=assets.depreciation["sales"],
        other_sales_expenses=indexed(o.sales_monthly * 12.0),
        tax_rate=list(a.tax_rates),
        working_capital_policy=WorkingCapitalPolicy(
            receivable_days=draws.receivable_days,
            receivable_share=w.credit_sales_share,
            inventory_days=draws.inventory_days,
            payable_days=draws.payable_days,
            payable_share=w.credit_purchases_share,
        ),
        initial_capex=assets.initial_capex,
        debt_share=q.financing.debt_share,
        loan_rate=q.financing.loan_rate,
        cost_of_equity=q.financing.required_return,
        terminal_growth=a.terminal_growth,
        capex=assets.replacements,
        terminal_capex=assets.terminal_capex,
        loss_carryforward=a.loss_carryforward,
        inflation=list(a.inflation_rates),
    )
