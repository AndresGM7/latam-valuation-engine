"""A synthetic country pack and a small questionnaire shared by the canvas tests.

The pack's numbers are round on purpose: the tests check arithmetic, not data.
"""

from datetime import date

from src.core.canvas.country import CountryPack
from src.core.canvas.questionnaire import (
    Asset,
    Financing,
    Market,
    Offer,
    Overheads,
    Questionnaire,
    Role,
    WorkingCapitalTerms,
)
from src.core.valuation.cases import Datum


def assumed(value: float, unit: str) -> Datum:
    return Datum(value=value, unit=unit, kind="assumption", note="Round number chosen for the tests.")


def make_pack(**changes) -> CountryPack:
    fields = dict(
        country="CO",
        name="Testland",
        currency="TST",
        reviewed=date(2026, 11, 30),
        minimum_wage_monthly=assumed(1000.0, "TST/month"),
        corporate_tax_rate=assumed(0.30, "ratio"),
        expected_inflation=assumed(0.10, "ratio"),
        employer_cost_factor=assumed(1.5, "ratio"),
        depreciation_years={
            "buildings": assumed(20, "years"),
            "machinery": assumed(10, "years"),
            "furniture": assumed(10, "years"),
            "vehicles": assumed(5, "years"),
            "computers": assumed(2, "years"),
        },
    )
    fields.update(changes)
    return CountryPack(**fields)


def make_questionnaire(**changes) -> Questionnaire:
    fields = dict(
        business_name="Test bakery",
        country="CO",
        horizon_years=4,
        market=Market(
            segment_size=10_000,
            segment_source="Made up for the tests",
            penetration_year1_min=0.03,
            penetration_year1_max=0.05,
            penetration_ceiling=0.05,
            yearly_growth_min=0.0,
            yearly_growth_mode=0.20,
            yearly_growth_max=0.50,
            purchases_per_customer_per_year=10,
        ),
        offer=Offer(price=50.0, price_uncertainty=0.10, variable_cost_share=0.40),
        assets=[
            Asset(name="oven", asset_class="machinery", area="production", quantity=2, unit_cost=5_000.0),
            Asset(name="laptop", asset_class="computers", area="admin", quantity=1, unit_cost=1_200.0),
        ],
        staff=[
            Role(title="baker", area="production", headcount=2, monthly_salary=1_000.0),
            Role(title="manager", area="admin", headcount=1, monthly_salary=2_000.0),
        ],
        overheads=Overheads(admin_monthly=500.0, sales_monthly=100.0, marketing_monthly=200.0, distribution_cost_share=0.05),
        working_capital=WorkingCapitalTerms(
            credit_sales_share=0.5,
            receivable_days=(20, 40),
            credit_purchases_share=1.0,
            payable_days=(30, 30),
            inventory_days=(10, 20),
        ),
        financing=Financing(debt_share=0.5, loan_rate=0.20, required_return=0.35),
    )
    fields.update(changes)
    return Questionnaire(**fields)
