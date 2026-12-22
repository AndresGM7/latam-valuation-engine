"""What a questionnaire says once the numbers are run.

`evaluate` returns, for one questionnaire:

- the central case (the plan with every uncertain quantity in the middle);
- a simulation of the uncertain quantities, as a range and a share of
  negative outcomes;
- a sensitivity table: how far the net present value moves when one driver
  goes from its low to its high value and the rest stay in the middle;
- checks against references outside the plan (minimum wage, a market-based
  required return, published lending rates, survival of new firms, sales of
  comparable businesses). A check states a comparison and its source; it does
  not pass or fail the plan;
- a ledger of every country parameter used, with its source or the note that
  justifies it.

The result is an estimate built on the user's assumptions. It is not an
appraisal and the output says so (`DISCLAIMER`).
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from functools import cache
from pathlib import Path

from ..financiero import FinancialPlan, PlanInputs, financial_plan
from ..valuation.cases import Datum, load_sources
from ..valuation.industry_betas import INDUSTRY_BETAS
from ..valuation.irr import net_present_value
from ..valuation.wacc import (
    DEFAULTS_2026,
    Country,
    convert_rate_between_currencies,
    relever_beta,
)
from .country import CountryPack, load_country_pack
from .monthly import MonthlyView, monthly_view
from .questionnaire import (
    Assumptions,
    Draws,
    Financing,
    Offer,
    Questionnaire,
    annual_payroll,
    central_draws,
    plan_inputs,
    resolve_assumptions,
    sample_draws,
    units_sold,
)
from .simulation import owners_net_present_value, simulate
from .solidity import solidity

DISCLAIMER = (
    "Indicative estimate built on the assumptions stated by the user. It is not an appraisal or a "
    "valuation opinion and it is not valid for judicial, tax, accounting or collateral purposes."
)
# Restating a US dollar rate in another currency needs the expected US inflation. The Federal
# Reserve's longer-run goal is used; it is an assumption of this module, not a forecast.
USD_EXPECTED_INFLATION = 0.02
TERMINAL_SHARE_NOTICE = 0.75
DAYS_IN_YEAR = 360
# Contribution margin (share of the price left after variable and channel costs) that earns the
# full margin part of the business-model fit. Inherited from the earlier canvas rule; a heuristic,
# not a benchmark.
FULL_MARGIN_SHARE = 0.5
_MARGINS_FILE = Path(__file__).resolve().parents[3] / "data" / "reference" / "industry_margins_emerging.json"


@cache
def industry_margins() -> dict:
    """Aggregate ratios of listed companies in emerging markets by industry (see the file's own description)."""
    return json.loads(_MARGINS_FILE.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Check:
    """A comparison with something outside the plan.

    `level` is 'notice' (the plan departs from the reference in the direction
    that flatters it) or 'context' (a figure to read the plan against).
    `values` holds the figures of the message, so a client can write it in
    another language; rates and shares are ratios (0.05 = 5%).
    """

    code: str
    level: str
    message: str
    reference: str | None = None
    values: dict[str, float | int | str] = field(default_factory=dict)


@dataclass(frozen=True)
class Sensitivity:
    driver: str
    low: str
    high: str
    npv_low: float
    npv_high: float

    @property
    def swing(self) -> float:
        return abs(self.npv_high - self.npv_low)


@dataclass(frozen=True)
class LedgerEntry:
    name: str
    value: float
    unit: str
    kind: str
    source: str | None
    as_of: str | None
    note: str | None


@dataclass(frozen=True)
class Evaluation:
    business_name: str
    country: str
    currency: str
    assumptions: Assumptions
    units: list[float]
    inputs: PlanInputs
    plan: FinancialPlan
    monthly: MonthlyView
    solidity: dict
    metrics: dict[str, float | int | str | dict[str, float] | None]
    simulation: dict | None
    sensitivity: list[Sensitivity]
    checks: list[Check]
    ledger: list[LedgerEntry]
    disclaimer: str = DISCLAIMER

    def to_dict(self) -> dict:
        statement, flow = self.plan.statement, self.plan.cash_flow
        return {
            "business_name": self.business_name,
            "country": self.country,
            "currency": self.currency,
            "disclaimer": self.disclaimer,
            "assumptions": asdict(self.assumptions),
            "yearly": {
                "units": self.units,
                "revenue": list(self.inputs.revenue),
                "operating_profit": statement.operating_profit,
                "net_income": statement.net_income,
                "capital_expenditure": flow.capital_expenditure,
                "free_cash_flow": flow.free_cash_flow,
                "investor_cash_flow": self.plan.investor_cash_flow,
            },
            "monthly": self.monthly.to_dict(),
            "solidity": self.solidity,
            "metrics": self.metrics,
            "simulation": self.simulation,
            "sensitivity": [{**asdict(s), "swing": s.swing} for s in self.sensitivity],
            "checks": [asdict(c) for c in self.checks],
            "ledger": [asdict(e) for e in self.ledger],
        }


def survival_weighted_npv(plan: FinancialPlan, survival: list[float], terminal_growth: float) -> float:
    """Net present value when the flow of every year is received only if the firm is still alive.

    `survival[t - 1]` is the share of new firms alive at the end of year t. The
    year-0 outlay is certain; a firm that closed pays and receives nothing more
    (no liquidation proceeds). After the horizon firms keep closing at the
    yearly rate of the last projected year, so the continuing flows are weighted
    too: with r that yearly rate, the flow of year n + k counts r^k times the
    share alive in year n. Mature firms close less often than that, so for a plan
    whose later flows are positive the figure is conservative; later losses are
    scaled down in the same way. Do not combine it with a required return that
    already carries the risk of failure: that would count the risk twice.
    """
    flows = plan.project_flows_with_perpetuity
    n = len(flows) - 1
    if len(survival) != n:
        raise ValueError("survival needs one share per projected year")
    before = survival[-2] if n > 1 else 1.0
    yearly = survival[-1] / before if before > 0 else 0.0
    growth, wacc = terminal_growth, plan.wacc
    base = plan.perpetuity * (wacc - growth) / (1.0 + growth)
    ratio = (1.0 + growth) * yearly / (1.0 + wacc)
    continuing = base * ratio / (1.0 - ratio)
    last_year = flows[-1] - plan.perpetuity
    weighted = [flows[0]] + [s * f for s, f in zip(survival[:-1], flows[1:-1], strict=True)]
    weighted.append(survival[-1] * (last_year + continuing))
    return net_present_value(wacc, weighted)


def market_required_return(
    q: Questionnaire, a: Assumptions, debt_share: float | None = None
) -> tuple[float, str] | None:
    """Cost of equity of a diversified investor, in local currency, for this industry and leverage.

    Risk-free rate plus the industry beta, relevered at `debt_share` (the share
    asked for in the questionnaire unless another is given, such as zero when no
    loan is taken) and the plan's tax rate, times the country's total equity
    risk premium (Damodaran), in US dollars, restated in local currency with the
    inflation differential (average expected inflation over the projected years). An owner with most of their wealth in one
    business usually requires more. None when the country has no premium on file.
    """
    try:
        country = Country(q.country.upper())
    except ValueError:
        return None
    if country not in DEFAULTS_2026:
        return None
    known = q.industry in INDUSTRY_BETAS
    beta = INDUSTRY_BETAS[q.industry].unlevered_beta if known else 1.0
    defaults = DEFAULTS_2026[country]
    debt = q.financing.debt_share if debt_share is None else debt_share
    levered = relever_beta(beta, debt / (1.0 - debt), a.tax_rate * 100.0)
    usd = defaults.risk_free_rate_pct + levered * defaults.equity_risk_premium_pct
    local = convert_rate_between_currencies(usd, USD_EXPECTED_INFLATION * 100.0, a.average_inflation * 100.0)
    basis = f"unlevered beta {beta:.2f} of '{q.industry}'" if known else "an unlevered beta of 1.00 (no industry given)"
    return local / 100.0, basis


def _fixed_costs_year1(q: Questionnaire, inputs: PlanInputs, plan: FinancialPlan) -> float:
    """Year-1 costs that do not vary with the units sold, depreciation included."""
    contribution = inputs.revenue[0] - inputs.variable_cost[0] - inputs.distribution_channels[0]
    return contribution - plan.statement.operating_profit[0]


def _metrics(
    q: Questionnaire, pack: CountryPack, a: Assumptions, units: list[float], inputs: PlanInputs, plan: FinancialPlan
) -> dict:
    flows = plan.cash_flow.free_cash_flow
    n = q.horizon_years
    running, lowest, payback = 0.0, 0.0, None
    for year, flow in enumerate(flows):
        running += flow
        lowest = min(lowest, running)
        if payback is None and year > 0 and running >= 0:
            payback = year
    present_inflows = plan.net_present_value - flows[0]
    terminal_share = None
    if present_inflows > 0 and plan.perpetuity > 0:
        terminal_share = plan.perpetuity / (1.0 + plan.wacc) ** n / present_inflows
    margin_share = 1.0 - q.offer.variable_cost_share - q.overheads.distribution_cost_share
    # Shares that add up to the whole price (0.95 + 0.05) leave a floating-point residue, not a margin.
    if math.isclose(margin_share, 0.0, abs_tol=1e-12):
        margin_share = 0.0
    unit_margin = q.offer.price * margin_share
    fixed_costs = _fixed_costs_year1(q, inputs, plan)
    break_even = fixed_costs / unit_margin if unit_margin > 0 else None
    survival = pack.survival_curve(n)
    return {
        "net_present_value": plan.net_present_value,
        "owners_net_present_value": owners_net_present_value(plan, inputs),
        "wacc": plan.wacc,
        "project_irr": plan.project_irr.rate if plan.project_irr.status == "unique" else None,
        "project_irr_status": plan.project_irr.status,
        "initial_outlay": -flows[0],
        "debt": plan.debt,
        "equity": plan.equity,
        "peak_funding_need": -lowest,
        "payback_year": payback,
        "units_year1": units[0],
        # Year-1 cost of the staff by area, employer charges included (the figure the plan uses).
        "payroll_year1": annual_payroll(q, a),
        "units_per_day_year1": units[0] / DAYS_IN_YEAR,
        "unit_margin_year1": unit_margin,
        "break_even_units_year1": break_even,
        "operating_margin_last_year": (
            plan.statement.operating_profit[-1] / inputs.revenue[-1] if inputs.revenue[-1] > 0 else None
        ),
        "terminal_value_share": terminal_share,
        "survival_weighted_npv": (
            survival_weighted_npv(plan, survival, inputs.terminal_growth) if survival else None
        ),
        "business_model_fit": _business_model_fit(margin_share, fixed_costs, break_even, units[0]),
    }


def _business_model_fit(
    margin_share: float, fixed_costs: float, break_even: float | None, units_year1: float
) -> dict[str, float]:
    """A 0-100 heuristic score of whether the plan's own numbers hold a business together.

    Two parts, each from 0 to 1:
    - contribution_margin: the share of the price left after variable and channel costs, full marks at
      FULL_MARGIN_SHARE;
    - fixed_cost_coverage: the year-1 units of the central case over the units needed to cover the
      year-1 fixed costs. A plan with no margin per unit, or with no fixed costs at all (no staff,
      overheads or assets), gets 0: there is nothing it pays for, or nothing it can pay with.
    """
    margin = min(1.0, max(0.0, margin_share) / FULL_MARGIN_SHARE)
    coverage = 0.0
    if break_even is not None and fixed_costs > 0:
        coverage = min(1.0, units_year1 / break_even)
    return {
        "score": 100.0 * (margin + coverage) / 2.0,
        "contribution_margin": margin,
        "fixed_cost_coverage": coverage,
    }


def _sensitivity(q: Questionnaire, pack: CountryPack) -> list[Sensitivity]:
    base = central_draws(q)
    n = q.horizon_years
    m, band = q.market, q.offer.price_uncertainty

    def npv(
        questionnaire: Questionnaire = q,
        draws: Draws = base,
        transform: Callable[[PlanInputs], PlanInputs] | None = None,
    ) -> float:
        inputs = plan_inputs(questionnaire, pack, draws)
        return financial_plan(transform(inputs) if transform else inputs).net_present_value

    def with_offer(**changes: float) -> Questionnaire:
        # Rebuilt through validation: an endpoint outside what the questionnaire accepts drops the row.
        return q.model_copy(update={"offer": Offer(**{**q.offer.model_dump(), **changes})})

    def with_financing(**changes: float) -> Questionnaire:
        return q.model_copy(update={"financing": Financing(**{**q.financing.model_dump(), **changes})})

    def payroll(factor: float) -> Callable[[PlanInputs], PlanInputs]:
        def scale(inputs: PlanInputs) -> PlanInputs:
            return replace(
                inputs,
                production_salaries=[x * factor for x in inputs.production_salaries],
                admin_salaries=[x * factor for x in inputs.admin_salaries],
                sales_salaries=[x * factor for x in inputs.sales_salaries],
            )

        return scale

    share = q.offer.variable_cost_share
    required = q.financing.required_return
    cases: list[tuple[str, str, str, Callable[[], float], Callable[[], float]]] = [
        (
            "first-year penetration",
            f"{m.penetration_year1_min:.2%}", f"{m.penetration_year1_max:.2%}",
            lambda: npv(draws=replace(base, penetration_year1=m.penetration_year1_min)),
            lambda: npv(draws=replace(base, penetration_year1=m.penetration_year1_max)),
        ),
        (
            "yearly growth of customers",
            f"{m.yearly_growth_min:.1%}", f"{m.yearly_growth_max:.1%}",
            lambda: npv(draws=replace(base, growth=[m.yearly_growth_min] * (n - 1))),
            lambda: npv(draws=replace(base, growth=[m.yearly_growth_max] * (n - 1))),
        ),
        (
            "price",
            f"-{band:.0%}", f"+{band:.0%}",
            lambda: npv(draws=replace(base, price_factor=[1.0 - band] * n)),
            lambda: npv(draws=replace(base, price_factor=[1.0 + band] * n)),
        ),
        (
            "variable cost share",
            f"{share * 0.9:.1%}", f"{min(share * 1.1, 1.0):.1%}",
            lambda: npv(with_offer(variable_cost_share=share * 0.9)),
            lambda: npv(with_offer(variable_cost_share=min(share * 1.1, 1.0))),
        ),
        (
            "payroll",
            "-10%", "+10%",
            lambda: npv(transform=payroll(0.9)),
            lambda: npv(transform=payroll(1.1)),
        ),
        (
            "required return of the owners",
            f"{required - 0.02:.1%}", f"{required + 0.02:.1%}",
            lambda: npv(with_financing(required_return=required - 0.02)),
            lambda: npv(with_financing(required_return=required + 0.02)),
        ),
    ]
    rows = []
    for driver, low, high, at_low, at_high in cases:
        try:
            row = Sensitivity(driver, low, high, at_low(), at_high())
        except ValueError:
            # An endpoint is outside what the questionnaire accepts, or leaves no finite value
            # (a rate not above the growth after the horizon).
            continue
        if row.swing > 0:
            rows.append(row)
    return sorted(rows, key=lambda r: r.swing, reverse=True)


def _cite(*parts: str | None) -> str:
    """The parts of a citation that are stated, joined by commas (an assumption may have no locator or date)."""
    return ", ".join(part for part in parts if part)


def _reference(datum: Datum) -> str | None:
    if datum.source is None:
        return datum.note
    source = load_sources()[datum.source]
    as_of = f" (as of {datum.as_of})" if datum.as_of else ""
    text = f"{_cite(source.title, source.publisher, datum.locator)}{as_of}. {source.url}"
    return f"{text} Note: {datum.note}" if datum.note else text


def _checks(
    q: Questionnaire, pack: CountryPack, a: Assumptions, units: list[float], inputs: PlanInputs, metrics: dict
) -> list[Check]:  # `metrics["debt"]` is the loan actually taken
    checks: list[Check] = []
    money = pack.currency
    m = q.market

    minimum = pack.minimum_wage_monthly
    below = [r for r in q.staff if r.headcount > 0 and r.monthly_salary < minimum.value]
    if below:
        names = ", ".join(sorted(r.title for r in below))
        checks.append(Check(
            "salary_below_minimum_wage", "notice",
            f"These roles are paid less than the monthly minimum wage of {minimum.value:,.0f} {money}: {names}. "
            "Unless they are part-time, payroll is understated.",
            _reference(minimum),
            {"minimum_wage": minimum.value, "roles": names},
        ))

    latest = pack.latest_inflation
    rates = a.inflation_rates
    if latest is not None and abs(latest.value - rates[0]) > 0.005:
        path = (
            f"{rates[0]:.1%} a year" if max(rates) - min(rates) < 1e-9
            else f"{rates[0]:.1%} in {a.first_year} and {rates[-1]:.1%} in {a.first_year + q.horizon_years - 1}"
        )
        checks.append(Check(
            "inflation_assumed_vs_latest", "context",
            f"Prices and costs are indexed at {path}. The latest twelve-month inflation in {pack.name} is "
            f"{latest.value:.1%}.",
            _reference(latest),
            {
                "constant": int(max(rates) - min(rates) < 1e-9), "first_rate": rates[0], "last_rate": rates[-1],
                "first_year": a.first_year,
                "last_year": a.first_year + q.horizon_years - 1, "latest": latest.value,
            },
        ))

    dated = [
        label
        for label, in_use in (
            ("expected inflation", q.inflation is None and bool(pack.expected_inflation_path)),
            ("the legislated tax rates", q.tax_rate is None and bool(pack.corporate_tax_schedule)),
        )
        if in_use
    ]
    if q.first_year is None and dated:
        follow = " and ".join(dated)
        checks.append(Check(
            "first_year_assumed", "context",
            f"The calendar year of year 1 was not stated, so it is taken as {a.first_year}, the year after the "
            f"data for {pack.name} was reviewed ({pack.reviewed}). {follow[0].upper() + follow[1:]} follow that "
            "calendar; state `first_year` if the plan starts in another year.",
            values={
                "first_year": a.first_year, "reviewed": str(pack.reviewed),
                "follows_inflation": int("expected inflation" in dated), "follows_tax": int("the legislated tax rates" in dated),
            },
        ))

    market = market_required_return(q, a, q.financing.debt_share if metrics["debt"] > 0 else 0.0)
    if market is not None:
        rate, basis = market
        level = "notice" if q.financing.required_return < rate else "context"
        verb = "below" if level == "notice" else "at or above"
        checks.append(Check(
            "required_return_vs_market", level,
            f"The owners' required return ({q.financing.required_return:.1%}) is {verb} the cost of equity of a "
            f"diversified investor in {pack.name} ({rate:.1%} in {money}, from {basis} and {a.average_inflation:.1%} "
            "average expected inflation). An owner whose wealth is concentrated in the business usually requires more.",
            "Damodaran country risk premiums (July 2026 edition) and industry betas (January 2026 edition), see THIRD_PARTY.md.",
            {
                "required_return": q.financing.required_return, "market_return": rate,
                "average_inflation": a.average_inflation, "industry": q.industry if q.industry in INDUSTRY_BETAS else "",
                "unlevered_beta": INDUSTRY_BETAS[q.industry].unlevered_beta if q.industry in INDUSTRY_BETAS else 1.0,
            },
        ))

    lending = pack.small_business_lending_rate
    if lending is not None and metrics["debt"] > 0:
        level = "notice" if q.financing.loan_rate < lending.value else "context"
        verb = "below" if level == "notice" else "at or above"
        checks.append(Check(
            "loan_rate_vs_published_rate", level,
            f"The loan rate ({q.financing.loan_rate:.1%}) is {verb} the published reference for small-business "
            f"credit ({lending.value:.1%}).",
            _reference(lending),
            {"loan_rate": q.financing.loan_rate, "reference_rate": lending.value},
        ))

    share = metrics["terminal_value_share"]
    if share is not None and share > TERMINAL_SHARE_NOTICE:
        checks.append(Check(
            "value_mostly_after_the_horizon", "notice",
            f"{share:.0%} of the present value of the inflows comes from the years after year {q.horizon_years}. "
            "The result depends mostly on the business still running, and growing with prices, after the plan ends.",
            values={"share": share, "horizon_years": q.horizon_years},
        ))

    break_even = metrics["break_even_units_year1"]
    ceiling_units = m.segment_size * m.penetration_ceiling * m.purchases_per_customer_per_year
    if m.capacity_units_per_year is not None:
        ceiling_units = min(ceiling_units, m.capacity_units_per_year)
    if break_even is None:
        checks.append(Check(
            "no_margin_per_unit", "notice",
            "Variable cost plus distribution cost take the whole price: each unit sold loses money.",
        ))
    elif break_even > ceiling_units:
        checks.append(Check(
            "break_even_above_ceiling", "notice",
            f"Covering the first-year fixed costs takes {math.ceil(break_even):,} units, more than the {ceiling_units:,.0f} "
            "the business can sell at its penetration ceiling and capacity.",
            values={"break_even_units": math.ceil(break_even), "ceiling_units": ceiling_units},
        ))
    else:
        checks.append(Check(
            "break_even", "context",
            f"Covering the first-year fixed costs takes {math.ceil(break_even):,} units; the central case sells "
            f"{units[0]:,.0f} in year 1 ({metrics['units_per_day_year1']:,.1f} per day over {DAYS_IN_YEAR} days).",
            values={
                "break_even_units": math.ceil(break_even), "units_year1": units[0],
                "units_per_day": metrics["units_per_day_year1"], "days_in_year": DAYS_IN_YEAR,
            },
        ))

    if m.capacity_units_per_year is None:
        checks.append(Check(
            "capacity_not_stated", "context",
            "No capacity was stated, so the plan assumes the staff and assets listed can deliver every unit demanded.",
        ))
    elif any(u >= m.capacity_units_per_year for u in units):
        checks.append(Check(
            "capacity_binds", "context",
            f"In the central case demand reaches the stated capacity of {m.capacity_units_per_year:,.0f} units a year.",
            values={"capacity": m.capacity_units_per_year},
        ))

    survival = pack.survival_curve(q.horizon_years)
    if survival:
        last_age = max(pack.survival)
        checks.append(Check(
            "survival_of_new_firms", "context",
            f"In {pack.name}, {pack.survival[last_age].value:.0%} of new firms are still operating after {last_age} "
            f"years. Weighting every year's flow by the share of firms still alive gives a net present value of "
            f"{metrics['survival_weighted_npv']:,.0f} {money}, against {metrics['net_present_value']:,.0f} if the "
            "plan holds.",
            _reference(pack.survival[last_age]),
            {
                "surviving_share": pack.survival[last_age].value, "age_years": last_age,
                "survival_weighted_npv": metrics["survival_weighted_npv"], "net_present_value": metrics["net_present_value"],
            },
        ))

    listed = industry_margins()
    plan_margin = metrics["operating_margin_last_year"]
    if q.industry in listed["industries"] and plan_margin is not None:
        row = listed["industries"][q.industry]
        level = "notice" if plan_margin > row["operating_margin"] else "context"
        checks.append(Check(
            "operating_margin_vs_listed_companies", level,
            f"The operating margin of year {q.horizon_years} is {plan_margin:.1%}. The {row['firms']} listed companies "
            f"of '{q.industry}' in emerging markets earn {row['operating_margin']:.1%} in aggregate. They are not "
            "small businesses, but a margin several times theirs needs a reason the plan can name.",
            f"{listed['publisher']}, operating and net margins by industry, emerging markets, "
            f"updated {next(iter(listed['files'].values()))['date_updated']} (see THIRD_PARTY.md).",
            {
                "plan_margin": plan_margin, "horizon_years": q.horizon_years, "firms": row["firms"],
                "listed_margin": row["operating_margin"], "industry": q.industry,
            },
        ))

    if q.reference_sector is not None:
        reference = pack.sales_per_business[q.reference_sector]
        ratio = inputs.revenue[0] / reference.value
        checks.append(Check(
            "first_year_sales_vs_comparable_businesses", "context",
            f"First-year revenue in the central case is {ratio:,.1f} times the reference for "
            f"'{q.reference_sector}' ({reference.value:,.0f} {reference.unit}).",
            _reference(reference),
            {"ratio": ratio, "sector": q.reference_sector, "reference_value": reference.value, "reference_unit": reference.unit},
        ))
    return checks


def _ledger(q: Questionnaire, pack: CountryPack, a: Assumptions) -> list[LedgerEntry]:
    def entry(name: str, datum: Datum, used: float, overridden: bool) -> LedgerEntry:
        if overridden:
            return LedgerEntry(
                name, used, datum.unit, "override", None, None,
                f"Set in the questionnaire; the country default is {datum.value:g}.",
            )
        source = load_sources()[datum.source] if datum.source else None
        return LedgerEntry(
            name, used, datum.unit, datum.kind,
            f"{_cite(source.title, datum.locator)}. {source.url}" if source else None,
            str(datum.as_of) if datum.as_of else None,
            datum.note,
        )

    years = range(a.first_year, a.first_year + q.horizon_years)

    def used(lookup) -> list[tuple[str, Datum]]:
        """Each entry a calendar lookup returns for the projected years, once, in calendar order."""
        seen: dict[str, Datum] = {}
        for year in years:
            name, datum = lookup(year)
            seen.setdefault(name, datum)
        return list(seen.items())

    rows: list[LedgerEntry] = []
    if q.inflation is not None:
        rows.append(entry("expected_inflation", pack.expected_inflation, q.inflation, True))
    else:
        # The long-run value is also listed when it sets the growth after the horizon (no terminal growth stated
        # and the year after the horizon is past the path), even if the path covers every projected year.
        rows += [entry(name, datum, datum.value, False) for name, datum in used(pack.inflation_datum)]
        long_run_sets_growth = (
            q.terminal_growth is None
            and pack.inflation_datum(a.first_year + q.horizon_years)[0] == "expected_inflation"
        )
        if long_run_sets_growth and all(name != "expected_inflation" for name, _ in used(pack.inflation_datum)):
            rows.append(entry("expected_inflation", pack.expected_inflation, pack.expected_inflation.value, False))
    if q.tax_rate is not None:
        rows.append(entry("corporate_tax_rate", pack.corporate_tax_rate, q.tax_rate, True))
    else:
        rows += [entry(name, datum, datum.value, False) for name, datum in used(pack.tax_rate_datum)]
    rule = pack.tax_loss_carryforward
    if rule is not None:
        source = load_sources()[rule.source] if rule.source else None
        rows.append(LedgerEntry(
            "tax_loss_carryforward", float(rule.years or 0), f"years (0 = no limit); {rule.describe()}", rule.kind,
            f"{_cite(source.title, rule.locator)}. {source.url}" if source else None,
            str(rule.as_of) if rule.as_of else None,
            rule.note,
        ))
    rows += [
        entry("employer_cost_factor", pack.employer_cost_factor, a.employer_cost_factor, q.employer_cost_factor is not None),
        entry("minimum_wage_monthly", pack.minimum_wage_monthly, pack.minimum_wage_monthly.value, False),
    ]
    for asset_class in sorted({asset.asset_class for asset in q.assets if asset.useful_life_years is None}):
        datum = pack.depreciation_years[asset_class]
        rows.append(entry(f"depreciation_years.{asset_class}", datum, datum.value, False))
    rows.append(LedgerEntry(
        "terminal_growth", a.terminal_growth, "ratio", "override" if q.terminal_growth is not None else "assumption",
        None, None,
        "Set in the questionnaire." if q.terminal_growth is not None
        else "Equal to the expected inflation after the horizon: the business then grows with prices and not in volume.",
    ))
    return rows


def evaluate(
    q: Questionnaire, pack: CountryPack | None = None, *, iterations: int = 2000, seed: int | None = 0
) -> Evaluation:
    """Run the central case, the simulation, the sensitivity table and the checks of one questionnaire."""
    pack = pack or load_country_pack(q.country)
    if q.reference_sector is not None and q.reference_sector not in pack.sales_per_business:
        raise ValueError(
            f"no sales reference {q.reference_sector!r} for {pack.country}; available: {sorted(pack.sales_per_business)}"
        )
    a = resolve_assumptions(q, pack)
    draws = central_draws(q)
    inputs = plan_inputs(q, pack, draws)
    plan = financial_plan(inputs)
    units = units_sold(q, draws)
    metrics = _metrics(q, pack, a, units, inputs, plan)
    seasonality, start = q.market.seasonality, q.start_month
    monthly = monthly_view(inputs, plan, seasonality, start)
    metrics["peak_funding_need_monthly"] = monthly.peak_funding_need
    metrics["peak_funding_month"] = monthly.peak_funding_month
    simulation = None
    if iterations > 0:
        simulation = simulate(
            lambda rng: plan_inputs(q, pack, sample_draws(q, rng)),
            iterations,
            seed,
            peak_funding=lambda i, p: monthly_view(i, p, seasonality, start).peak_funding_need,
        ).summary()
    return Evaluation(
        business_name=q.business_name,
        country=pack.country,
        currency=pack.currency,
        assumptions=a,
        units=units,
        inputs=inputs,
        plan=plan,
        monthly=monthly,
        solidity=solidity(q, pack, a, inputs, plan),
        metrics=metrics,
        simulation=simulation,
        sensitivity=_sensitivity(q, pack),
        checks=_checks(q, pack, a, units, inputs, metrics),
        ledger=_ledger(q, pack, a),
    )
