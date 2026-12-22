"""What the plan says about its own strength: the loan, where the sales go, the value over time and inflation.

Everything here is read from the yearly plan that is valued; nothing is a new
assumption. The pieces:

- `loan`: the French schedule of the plan's debt, split into capital, interest and payment.
- `costs`: each year's sales split into the lines of the income statement, so the
  bars add up to the sales when the business earns a profit.
- `value`: the value of the business at the end of each year, which is the present value at that
  date of the flows that follow (the perpetuity included), also in prices of year 1 and net of the
  debt still owed.
- `ratios`: margins and two coverage ratios.
- `inflation`: the net present value if inflation were some points higher or lower in every year,
  with the discount rates left as stated and with them moved along with inflation.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..financiero import FinancialPlan, PlanInputs, financial_plan
from .country import CountryPack
from .questionnaire import (
    Assumptions,
    Financing,
    Questionnaire,
    central_draws,
    plan_inputs,
    resolve_assumptions,
)

INFLATION_SHIFTS = (-0.04, -0.02, 0.0, 0.02, 0.04)


def _share(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator > 0 else None


def loan_view(plan: FinancialPlan, rate: float) -> dict:
    rows = plan.schedule
    return {
        "disbursed": plan.debt,
        "rate": rate,
        "balance": [row.balance for row in rows],
        "payment": [row.payment for row in rows[1:]],
        "interest": [row.interest for row in rows[1:]],
        "principal": [row.principal for row in rows[1:]],
    }


def costs_view(inputs: PlanInputs, plan: FinancialPlan) -> dict:
    s = plan.statement
    payroll = [
        p + a + v
        for p, a, v in zip(inputs.production_salaries, inputs.admin_salaries, inputs.sales_salaries, strict=True)
    ]
    other = [
        a + v + c
        for a, v, c in zip(
            inputs.other_admin_expenses, inputs.other_sales_expenses, inputs.communication_channels, strict=True
        )
    ]
    depreciation = [
        p + a + v
        for p, a, v in zip(
            inputs.production_depreciation, inputs.admin_depreciation, inputs.sales_depreciation, strict=True
        )
    ]
    return {
        "cost_of_goods_sold": list(inputs.variable_cost),
        "payroll": payroll,
        "other_operating": other,
        "distribution": list(inputs.distribution_channels),
        "depreciation": depreciation,
        "interest": list(s.interest),
        "taxes": list(s.taxes),
        "net_income": list(s.net_income),
    }


def value_view(plan: FinancialPlan, price_index: Sequence[float]) -> dict:
    """Value of the project at the end of year t, t = 0..n: V_n is the perpetuity and V_t = (V_t+1 + F_t+1) / (1 + wacc)."""
    n = len(plan.statement.net_income)
    flows = list(plan.cash_flow.free_cash_flow)
    flows[-1] = plan.project_flows_with_perpetuity[-1] - plan.perpetuity
    value = [0.0] * (n + 1)
    value[n] = plan.perpetuity
    for t in range(n - 1, -1, -1):
        value[t] = (value[t + 1] + flows[t + 1]) / (1.0 + plan.wacc)
    index = [1.0, *price_index]
    debt = [row.balance for row in plan.schedule]
    return {
        "price_index": index,
        "business": value,
        "business_real": [v / i for v, i in zip(value, index, strict=True)],
        "owners": [v - d for v, d in zip(value, debt, strict=True)],
        "owners_real": [(v - d) / i for v, d, i in zip(value, debt, index, strict=True)],
    }


def cash_for_debt_service(inputs: PlanInputs, plan: FinancialPlan) -> list[float]:
    """Cash a year leaves before paying the loan: operating profit plus depreciation, less the taxes of the
    income statement (the ones actually paid, after interest) and the growth of working capital.

    In the last year the valuation does not count the recovery of working capital (a going concern keeps
    it), so that year's increment is the one the going concern needs: terminal growth times working capital."""
    s, flow = plan.statement, plan.cash_flow
    depreciation = [
        p + a + v
        for p, a, v in zip(
            inputs.production_depreciation, inputs.admin_depreciation, inputs.sales_depreciation, strict=True
        )
    ]
    increments = list(flow.working_capital_increment[1:])
    increments[-1] = inputs.terminal_growth * plan.working_capital.net_working_capital[-1]
    return [
        o + d - tax - w
        for o, d, tax, w in zip(s.operating_profit, depreciation, s.taxes, increments, strict=True)
    ]


def ratios_view(inputs: PlanInputs, plan: FinancialPlan) -> dict:
    s = plan.statement
    revenue = list(inputs.revenue)
    payments = [row.payment for row in plan.schedule[1:]]
    return {
        "gross_margin": [_share(g, r) for g, r in zip(s.gross_profit, revenue, strict=True)],
        "operating_margin": [_share(o, r) for o, r in zip(s.operating_profit, revenue, strict=True)],
        "net_margin": [_share(x, r) for x, r in zip(s.net_income, revenue, strict=True)],
        "interest_coverage": [
            (o / i if i > 0 else None) for o, i in zip(s.operating_profit, s.interest, strict=True)
        ],
        "debt_service_coverage": [
            (c / p if p > 0 else None) for c, p in zip(cash_for_debt_service(inputs, plan), payments, strict=True)
        ],
    }


def inflation_view(q: Questionnaire, pack: CountryPack, a: Assumptions) -> list[dict]:
    """Net present value with every year's inflation moved by a few points, in two ways.

    With rates left as stated, only the cash flows react: this is what the plan says if the owners'
    required return and the loan rate did not move. With rates adjusted, both are scaled by the change of
    the average price level (1 + k') = (1 + k) x (1 + average inflation') / (1 + average inflation), which
    is how a lender or an owner would reprice."""
    base_average = a.average_inflation
    draws = central_draws(q)
    rows = []
    for shift in INFLATION_SHIFTS:
        try:
            shifted = resolve_assumptions(q, pack, shift)
            fixed = financial_plan(plan_inputs(q, pack, draws, shift)).net_present_value
        except ValueError:
            # The shifted inflation leaves what the questionnaire accepts, or no finite value exists.
            continue
        try:
            if shift == 0.0:
                adjusted: float | None = fixed
            else:
                factor = (1.0 + shifted.average_inflation) / (1.0 + base_average)
                f = q.financing
                financing = Financing(
                    **{
                        **f.model_dump(),
                        "required_return": (1.0 + f.required_return) * factor - 1.0,
                        "loan_rate": (1.0 + f.loan_rate) * factor - 1.0,
                    }
                )
                adjusted = financial_plan(
                    plan_inputs(q.model_copy(update={"financing": financing}), pack, draws, shift)
                ).net_present_value
        except ValueError:
            # The moved rates leave what the questionnaire accepts (a rate below zero or above its ceiling, or
            # not above the growth after the horizon): the row keeps the result with the rates as stated.
            adjusted = None
        rows.append(
            {
                "shift": shift,
                "average_inflation": shifted.average_inflation,
                "npv_rates_as_stated": fixed,
                "npv_rates_adjusted": adjusted,
            }
        )
    return rows


def solidity(q: Questionnaire, pack: CountryPack, a: Assumptions, inputs: PlanInputs, plan: FinancialPlan) -> dict:
    return {
        "loan": loan_view(plan, q.financing.loan_rate),
        "costs": costs_view(inputs, plan),
        "value": value_view(plan, a.price_index()),
        "ratios": ratios_view(inputs, plan),
        "inflation": inflation_view(q, pack, a),
    }
