"""The questionnaire: from answers to the yearly inputs of the financial chain.

Expected values are worked out by hand from the round numbers in
`canvas_fixtures.py`.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from pydantic import ValidationError

from src.core.canvas.questionnaire import (
    Asset,
    Draws,
    Market,
    WorkingCapitalTerms,
    annual_payroll,
    asset_schedule,
    central_draws,
    plan_inputs,
    resolve_assumptions,
    sample_draws,
    units_sold,
)

from .canvas_fixtures import assumed, make_pack, make_questionnaire

PACK = make_pack()
Q = make_questionnaire()
CENTRAL = central_draws(Q)
INDEX = [1.0, 1.1, 1.21, 1.331]


def market(**changes) -> Market:
    return Q.market.model_copy(update=changes)


class TestCentralDraws:
    def test_midpoints_and_most_likely_growth(self):
        assert CENTRAL.penetration_year1 == pytest.approx(0.04)
        assert list(CENTRAL.growth) == [0.20, 0.20, 0.20]
        assert list(CENTRAL.price_factor) == [1.0, 1.0, 1.0, 1.0]
        assert (CENTRAL.receivable_days, CENTRAL.payable_days, CENTRAL.inventory_days) == (30, 30, 15)


class TestUnitsSold:
    def test_customers_grow_until_the_ceiling_and_buy_ten_times_a_year(self):
        # 400 customers, then 480, then the ceiling of 500 (5% of 10,000)
        assert units_sold(Q, CENTRAL) == pytest.approx([4000.0, 4800.0, 5000.0, 5000.0])

    def test_first_year_penetration_above_the_ceiling_is_capped(self):
        draws = replace(CENTRAL, penetration_year1=0.06)
        assert units_sold(Q, draws)[0] == pytest.approx(5000.0)

    def test_capacity_caps_units_and_not_customers(self):
        q = make_questionnaire(market=market(capacity_units_per_year=4500.0))
        assert units_sold(q, CENTRAL) == pytest.approx([4000.0, 4500.0, 4500.0, 4500.0])

    def test_negative_growth_shrinks_the_customer_base(self):
        draws = replace(CENTRAL, growth=[-0.5, 0.0, 0.0])
        assert units_sold(Q, draws) == pytest.approx([4000.0, 2000.0, 2000.0, 2000.0])


class TestPlanInputs:
    INPUTS = plan_inputs(Q, PACK, CENTRAL)

    def test_revenue_is_units_times_the_price_indexed_to_inflation(self):
        assert self.INPUTS.revenue == pytest.approx([200_000.0, 264_000.0, 302_500.0, 332_750.0])

    def test_variable_cost_is_its_share_of_revenue(self):
        assert self.INPUTS.variable_cost == pytest.approx([80_000.0, 105_600.0, 121_000.0, 133_100.0])

    def test_price_factor_scales_the_price_of_its_year_only(self):
        draws = replace(CENTRAL, price_factor=[1.0, 0.9, 1.0, 1.0])
        assert plan_inputs(Q, PACK, draws).revenue == pytest.approx([200_000.0, 237_600.0, 302_500.0, 332_750.0])

    def test_payroll_is_twelve_months_with_employer_charges_indexed_to_inflation(self):
        # production: 2 x 1,000 x 12 x 1.5; admin: 1 x 2,000 x 12 x 1.5; nobody in sales
        assert annual_payroll(Q, resolve_assumptions(Q, PACK)) == {"production": 36_000.0, "admin": 36_000.0, "sales": 0.0}
        assert self.INPUTS.production_salaries == pytest.approx([36_000.0 * i for i in INDEX])
        assert self.INPUTS.admin_salaries == pytest.approx([36_000.0 * i for i in INDEX])
        assert self.INPUTS.sales_salaries == [0.0, 0.0, 0.0, 0.0]

    def test_overheads_are_twelve_months_indexed_and_distribution_follows_revenue(self):
        assert self.INPUTS.other_admin_expenses == pytest.approx([6_000.0 * i for i in INDEX])
        assert self.INPUTS.other_sales_expenses == pytest.approx([1_200.0 * i for i in INDEX])
        assert self.INPUTS.communication_channels == pytest.approx([2_400.0 * i for i in INDEX])
        assert self.INPUTS.distribution_channels == pytest.approx([10_000.0, 13_200.0, 15_125.0, 16_637.5])

    def test_tax_financing_and_working_capital_terms_pass_through(self):
        policy = self.INPUTS.working_capital_policy
        assert self.INPUTS.tax_rate == [0.30] * 4
        assert (self.INPUTS.debt_share, self.INPUTS.loan_rate, self.INPUTS.cost_of_equity) == (0.5, 0.20, 0.35)
        assert (policy.receivable_days, policy.receivable_share) == (30, 0.5)
        assert (policy.payable_days, policy.payable_share, policy.inventory_days) == (30, 1.0, 15)

    def test_terminal_growth_defaults_to_inflation(self):
        assert self.INPUTS.terminal_growth == 0.10
        assert plan_inputs(make_questionnaire(terminal_growth=0.04), PACK, CENTRAL).terminal_growth == 0.04

    def test_draws_of_the_wrong_length_are_rejected(self):
        with pytest.raises(ValueError, match="3 growth rates and 4 price factors"):
            plan_inputs(Q, PACK, replace(CENTRAL, growth=[0.1]))


class TestAssets:
    SCHEDULE = asset_schedule(Q, resolve_assumptions(Q, PACK))

    def test_initial_capex_is_quantity_times_unit_cost(self):
        assert self.SCHEDULE.initial_capex == pytest.approx(2 * 5_000.0 + 1_200.0)

    def test_depreciation_goes_to_the_area_of_each_asset(self):
        assert self.SCHEDULE.depreciation["production"] == pytest.approx([1_000.0] * 4)
        assert self.SCHEDULE.depreciation["sales"] == [0.0] * 4

    def test_an_asset_is_replaced_when_its_life_ends_at_the_prices_of_that_year(self):
        # the laptop lives 2 years: replaced in year 2 at 1,200 x index_2 = 1,200 x 1.1
        # and in year 4 at 1,200 x index_4 = 1,200 x 1.1^3 (year 1 is in today's prices)
        assert self.SCHEDULE.replacements == pytest.approx([0.0, 1_320.0, 0.0, 1_597.2])

    def test_depreciation_after_a_replacement_uses_the_new_cost(self):
        assert self.SCHEDULE.depreciation["admin"] == pytest.approx([600.0, 600.0, 660.0, 660.0])

    def test_terminal_reinvestment_is_the_replacement_cost_in_year_n_prices_spread_over_the_lives(self):
        expected = 10_000.0 * 1.1**3 / 10 + 1_200.0 * 1.1**3 / 2
        assert self.SCHEDULE.terminal_capex == pytest.approx(expected)

    def test_a_replacement_costs_what_the_other_costs_of_its_year_cost(self):
        """Same index for payroll and for a replacement: both are in the prices of year t."""
        inputs = plan_inputs(Q, PACK, CENTRAL)
        assert inputs.production_salaries[1] / inputs.production_salaries[0] == pytest.approx(
            self.SCHEDULE.replacements[1] / 1_200.0
        )

    def test_a_stated_life_overrides_the_country_default(self):
        oven = Asset(name="oven", asset_class="machinery", quantity=2, unit_cost=5_000.0, useful_life_years=4)
        schedule = asset_schedule(make_questionnaire(assets=[oven]), resolve_assumptions(Q, PACK))
        assert schedule.depreciation["production"] == pytest.approx([2_500.0] * 4)
        assert schedule.replacements == pytest.approx([0.0, 0.0, 0.0, 10_000.0 * 1.1**3])

    def test_a_business_without_assets_has_no_capex_and_no_depreciation(self):
        inputs = plan_inputs(make_questionnaire(assets=[]), PACK, CENTRAL)
        assert inputs.initial_capex == 0.0
        assert list(inputs.capex) == [0.0] * 4
        assert inputs.terminal_capex == 0.0
        assert inputs.production_depreciation == [0.0] * 4

    def test_replacements_reach_the_chain_as_capex_of_later_years(self):
        inputs = plan_inputs(Q, PACK, CENTRAL)
        assert list(inputs.capex) == pytest.approx([0.0, 1_320.0, 0.0, 1_597.2])
        assert inputs.terminal_capex == pytest.approx(self.SCHEDULE.terminal_capex)


class TestOverrides:
    def test_the_questionnaire_overrides_country_parameters(self):
        q = make_questionnaire(inflation=0.0, tax_rate=0.10, employer_cost_factor=1.2)
        a = resolve_assumptions(q, PACK)
        assert (a.inflation_rates, a.tax_rate, a.employer_cost_factor, a.terminal_growth) == ([0.0] * 4, 0.10, 1.2, 0.0)
        inputs = plan_inputs(q, PACK, CENTRAL)
        assert inputs.revenue == pytest.approx([200_000.0, 240_000.0, 250_000.0, 250_000.0])
        assert inputs.production_salaries == pytest.approx([28_800.0] * 4)
        assert inputs.tax_rate == [0.10] * 4

    def test_country_defaults_come_from_the_pack(self):
        a = resolve_assumptions(Q, make_pack(corporate_tax_rate=assumed(0.25, "ratio")))
        assert (a.inflation_rates, a.tax_rate, a.employer_cost_factor) == ([0.10] * 4, 0.25, 1.5)
        assert a.first_year == 2027 and a.terminal_growth == 0.10 and a.loss_carryforward is None
        assert a.useful_life == {"buildings": 20, "machinery": 10, "furniture": 10, "vehicles": 5, "computers": 2}


class TestTaxScheduleAndLives:
    SCHEDULED = make_pack(corporate_tax_schedule={2027: assumed(0.25, "ratio"), 2029: assumed(0.20, "ratio")})

    def test_first_year_applies_the_schedule_year_by_year(self):
        q = make_questionnaire(first_year=2026)
        assert plan_inputs(q, self.SCHEDULED, CENTRAL).tax_rate == [0.30, 0.25, 0.25, 0.20]
        assert resolve_assumptions(q, self.SCHEDULED).tax_rate == 0.30

    def test_without_a_first_year_the_plan_starts_the_year_after_the_review(self):
        # reviewed 2026-11-30: year 1 is 2027
        assert plan_inputs(Q, self.SCHEDULED, CENTRAL).tax_rate == [0.25, 0.25, 0.20, 0.20]

    def test_a_tax_rate_set_in_the_questionnaire_wins_over_the_schedule(self):
        q = make_questionnaire(first_year=2026, tax_rate=0.10)
        assert plan_inputs(q, self.SCHEDULED, CENTRAL).tax_rate == [0.10] * 4

    def test_a_life_from_a_tax_ceiling_is_rounded_up_to_whole_years(self):
        """30% a year is 3.33 years: three years would deduct more than the ceiling allows."""
        lives = {**PACK.depreciation_years, "computers": assumed(3.33, "years"), "vehicles": assumed(4.0, "years")}
        a = resolve_assumptions(Q, make_pack(depreciation_years=lives))
        assert a.useful_life["computers"] == 4 and a.useful_life["vehicles"] == 4


class TestInflationPath:
    PATH = make_pack(
        expected_inflation=assumed(0.04, "ratio"),
        expected_inflation_path={2027: assumed(0.20, "ratio"), 2028: assumed(0.10, "ratio")},
    )

    def test_each_year_takes_the_inflation_of_its_calendar_year_and_the_long_run_after_the_path(self):
        a = resolve_assumptions(Q, self.PATH)
        assert a.inflation_rates == [0.20, 0.10, 0.04, 0.04]
        assert a.terminal_growth == 0.04

    def test_years_before_the_path_take_its_first_entry(self):
        assert resolve_assumptions(make_questionnaire(first_year=2025), self.PATH).inflation_rates == [
            0.20, 0.20, 0.20, 0.10,
        ]

    def test_the_price_index_compounds_the_path_from_year_2(self):
        # year 1 is in today's prices; year 2 adds 10% (2028), years 3 and 4 add 4% each
        index = resolve_assumptions(Q, self.PATH).price_index()
        assert index == pytest.approx([1.0, 1.10, 1.10 * 1.04, 1.10 * 1.04**2])
        assert plan_inputs(Q, self.PATH, CENTRAL).admin_salaries == pytest.approx([36_000.0 * i for i in index])

    def test_a_single_rate_in_the_questionnaire_replaces_the_path(self):
        a = resolve_assumptions(make_questionnaire(inflation=0.07), self.PATH)
        assert a.inflation_rates == [0.07] * 4 and a.terminal_growth == 0.07

    def test_average_inflation_is_the_geometric_mean(self):
        a = resolve_assumptions(Q, self.PATH)
        assert a.average_inflation == pytest.approx((1.20 * 1.10 * 1.04 * 1.04) ** 0.25 - 1)

    def test_the_inflation_of_each_year_reaches_the_chain_for_indexed_tax_losses(self):
        assert plan_inputs(Q, self.PATH, CENTRAL).inflation == [0.20, 0.10, 0.04, 0.04]


class TestTaxLosses:
    def test_the_country_rule_reaches_the_chain(self):
        from src.core.canvas.country import TaxLossRule

        rule = TaxLossRule(years=5, cap_share=0.5, kind="assumption", note="Round numbers for the test.")
        inputs = plan_inputs(Q, make_pack(tax_loss_carryforward=rule), CENTRAL)
        assert (inputs.loss_carryforward.years, inputs.loss_carryforward.cap_share) == (5, 0.5)
        assert plan_inputs(Q, PACK, CENTRAL).loss_carryforward is None


class TestSampling:
    def test_every_draw_lies_inside_the_stated_bounds(self):
        rng = np.random.default_rng(7)
        for _ in range(300):
            d = sample_draws(Q, rng)
            assert 0.03 <= d.penetration_year1 <= 0.05
            assert all(0.0 <= g <= 0.50 for g in d.growth) and len(d.growth) == 3
            assert all(0.90 <= f <= 1.10 for f in d.price_factor) and len(d.price_factor) == 4
            assert 20 <= d.receivable_days <= 40 and d.payable_days == 30 and 10 <= d.inventory_days <= 20

    def test_sampling_covers_the_range_and_centres_on_the_mode(self):
        rng = np.random.default_rng(11)
        draws = [sample_draws(Q, rng) for _ in range(2000)]
        penetration = [d.penetration_year1 for d in draws]
        growth = [g for d in draws for g in d.growth]
        assert min(penetration) < 0.031 and max(penetration) > 0.049
        assert np.mean(penetration) == pytest.approx(0.04, abs=0.001)
        # mean of a triangular(0, 0.2, 0.5) is 0.7 / 3
        assert np.mean(growth) == pytest.approx(0.7 / 3, abs=0.005)

    def test_same_seed_same_draws(self):
        assert sample_draws(Q, np.random.default_rng(3)) == sample_draws(Q, np.random.default_rng(3))

    def test_no_uncertainty_gives_the_central_case(self):
        q = make_questionnaire(
            market=market(
                penetration_year1_min=0.04, penetration_year1_max=0.04,
                yearly_growth_min=0.20, yearly_growth_max=0.20,
            ),
            offer=Q.offer.model_copy(update={"price_uncertainty": 0.0}),
            working_capital=WorkingCapitalTerms(
                credit_sales_share=0.5, receivable_days=(30, 30), credit_purchases_share=1.0,
                payable_days=(30, 30), inventory_days=(15, 15),
            ),
        )
        sampled = sample_draws(q, np.random.default_rng(1))
        assert sampled == Draws(0.04, [0.20] * 3, [1.0] * 4, 30, 30, 15)


class TestValidation:
    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            ({"penetration_year1_min": 0.07}, "must not exceed penetration_year1_max"),
            ({"penetration_ceiling": 0.05, "penetration_year1_max": 0.055}, "must not exceed penetration_ceiling"),
            ({"yearly_growth_mode": 0.6}, "min <= mode <= max"),
        ],
    )
    def test_inconsistent_market_answers_are_rejected(self, changes, message):
        with pytest.raises(ValidationError, match=message):
            Market(**{**Q.market.model_dump(), **changes})

    def test_no_default_is_offered_for_penetration_or_growth(self):
        for field in ("penetration_year1_min", "penetration_year1_max", "penetration_ceiling",
                      "yearly_growth_min", "yearly_growth_mode", "yearly_growth_max"):
            answers = Q.market.model_dump()
            del answers[field]
            with pytest.raises(ValidationError, match=field):
                Market(**answers)

    def test_unknown_fields_are_rejected(self):
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            Market(**{**Q.market.model_dump(), "market_share": 0.1})

    def test_day_ranges_must_be_ordered(self):
        with pytest.raises(ValidationError, match="receivable_days"):
            WorkingCapitalTerms(
                credit_sales_share=0.5, receivable_days=(40, 20), credit_purchases_share=1.0,
                payable_days=(30, 30), inventory_days=(10, 20),
            )

    def test_unknown_asset_class_is_rejected(self):
        with pytest.raises(ValidationError, match="asset_class"):
            Asset(name="x", asset_class="land", quantity=1, unit_cost=1.0)


class TestWorkshopPresets:
    def test_relationship_kinds_map_to_the_terms_of_the_2016_workshop(self):
        terms = WorkingCapitalTerms.from_workshop_presets("communities", "dedicated_personal", "fairly_frequent")
        assert (terms.credit_sales_share, terms.receivable_days) == (0.15, (1, 10))
        assert (terms.credit_purchases_share, terms.payable_days) == (0.5, (15, 60))
        assert terms.inventory_days == (10, 20)

    def test_unknown_relationship_kind_is_an_error(self):
        with pytest.raises(KeyError):
            WorkingCapitalTerms.from_workshop_presets("friends", "personal", "infrequent")
