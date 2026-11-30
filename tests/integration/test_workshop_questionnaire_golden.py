"""Golden test: the questionnaire port reproduces one recorded run of the workshop workbook.

`tests/golden/workbook_questionnaire_483542c4.json` records, from the workbook
file whose SHA-256 starts with 483542c4, the answers typed in the panel, the
lookup tables, the values the random cells held in the saved run, and the
summary of the 500 iterations the workbook stored. The workbook itself is not
in the repository.

The expected values are the ones Excel cached. They are the same 24 chain
inputs that `tests/golden/workbook_run_483542c4.json` already feeds to the
financial chain, so the two golden tests together cover the workbook from the
panel to the net present value.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from src.core.canvas.simulation import simulate
from src.core.canvas.workshop_2016 import (
    WORKSHOP_2016_TABLES,
    WorkshopAnswers,
    WorkshopAsset,
    WorkshopDraws,
    WorkshopRole,
    channel_margin,
    draw_bounds,
    monthly_payroll,
    salary_index,
    sample_workshop_draws,
    workshop_plan_inputs,
)
from src.core.financiero import WORKBOOK_2016, financial_plan

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
RECORD = json.loads((GOLDEN / "workbook_questionnaire_483542c4.json").read_text(encoding="utf-8"))
CHAIN = json.loads((GOLDEN / "workbook_run_483542c4.json").read_text(encoding="utf-8"))
ANSWERS = {name: item["value"] for name, item in RECORD["answers"].items()}
TABLES = {name: item["value"] for name, item in RECORD["tables"].items()}
DRAWS = {name: item["value"] for name, item in RECORD["draws"].items()}
MID = {name: item["value"] for name, item in RECORD["intermediate"].items()}

# Labels of the workbook (Spanish) -> keys of the port.
RELATION = {
    "Personal": "personal",
    "Personal y dedicada": "dedicated_personal",
    "Autoservicio": "self_service",
    "Automatizada": "automated",
    "Por comunidades": "communities",
}
ROTATION = {"Muy Frecuente": "very_frequent", "Más o menos Frecuente": "fairly_frequent", "Poco Frecuente": "infrequent"}
ASSET_CLASS = {
    "Edificios": "buildings",
    "Maquinaria Y Equipos de operación": "machinery",
    "Maquinaria y euipos de Operación": "machinery",
    "Bienes inmuebles": "furniture",
    "Vehiculos": "vehicles",
    "Computadores": "computers",
}
LEVEL = {
    "Operario": "operator",
    "Técnico": "technician",
    "Tecnólogo": "technologist",
    "Profesional": "professional",
    "Especialista": "specialist",
    "Magister": "master",
}
DISTRIBUTION = {"Distribución Directa": "direct", "Distribución Indirecta": "indirect"}
COMMUNICATION = {"Comunicación Personal": "personal", "Comunicación Masiva": "mass"}


def profile_key(label: str) -> str:
    level = LEVEL[label.split()[0]]
    if level == "operator":
        return level
    if "sin experiencia" in label:
        return f"{level}_no_experience"
    return f"{level}_under_2_years" if "<2" in label else f"{level}_over_2_years"


WORKSHOP_ANSWERS = WorkshopAnswers(
    target_market=ANSWERS["target_market"],
    penetration_min=ANSWERS["penetration_min"],
    penetration_max=ANSWERS["penetration_max"],
    price=ANSWERS["price"],
    variable_cost_share=ANSWERS["variable_cost_share"],
    assets=[WorkshopAsset(ASSET_CLASS[a["asset_class"]], a["cost"], a["count"]) for a in ANSWERS["assets"]],
    asset_shares=tuple(ANSWERS["asset_shares"]),
    staff={
        area: [WorkshopRole(profile_key(r["profile"]), r["headcount"]) for r in roles]
        for area, roles in ANSWERS["staff"].items()
    },
    minimum_wage=ANSWERS["minimum_wage"],
    customer_relation=RELATION[ANSWERS["customer_relation"]],
    supplier_relation=RELATION[ANSWERS["supplier_relation"]],
    inventory_rotation=ROTATION[ANSWERS["inventory_rotation"]],
    distribution=DISTRIBUTION[ANSWERS["distribution"]],
    communication=COMMUNICATION[ANSWERS["communication"]],
    tax_rate=ANSWERS["tax_rate"],
    debt_share=ANSWERS["debt_share"],
    loan_rate=ANSWERS["loan_rate"],
    cost_of_equity=ANSWERS["cost_of_equity"],
)
PLAN_INPUTS = workshop_plan_inputs(WORKSHOP_ANSWERS, WorkshopDraws(**DRAWS))
REL = 1e-9


class TestRecordedTablesMatchThePort:
    def test_record_identifies_the_same_workbook_as_the_chain_record(self):
        assert RECORD["workbook"]["sha256"] == CHAIN["workbook"]["sha256"]
        assert RECORD["workbook"]["sha256"].startswith("483542c4")

    def test_salary_multiples_equal_the_sheet(self):
        recorded = {profile_key(label): value for label, value in TABLES["salary_multiples"].items()}
        assert recorded == pytest.approx(dict(WORKSHOP_2016_TABLES.salary_multiples), rel=1e-12)
        assert len(recorded) == 16

    def test_depreciation_lives_equal_the_sheet(self):
        recorded = {ASSET_CLASS[label]: years for label, years in TABLES["depreciation_years"].items()}
        assert recorded == dict(WORKSHOP_2016_TABLES.depreciation_years)

    @pytest.mark.parametrize("table", ["customer_relations", "supplier_relations"])
    def test_relation_terms_equal_the_sheet(self, table):
        port = getattr(WORKSHOP_2016_TABLES, table)
        recorded = {RELATION[label]: row for label, row in TABLES[table].items()}
        assert set(recorded) == set(port)
        for key, row in recorded.items():
            assert (port[key].min_days, port[key].max_days, port[key].share) == (
                row["min_days"], row["max_days"], row["share"],
            )

    def test_inventory_day_ranges_equal_the_sheet(self):
        recorded = {ROTATION[label]: (row["min_days"], row["max_days"]) for label, row in TABLES["inventory_rotation"].items()}
        assert recorded == dict(WORKSHOP_2016_TABLES.inventory_days)

    def test_inflation_bases_are_the_averages_of_the_recorded_series(self):
        consumer = TABLES["consumer_inflation_series"]
        producer = TABLES["producer_inflation_series"]
        assert len(consumer) == len(producer) == 15
        assert WORKSHOP_2016_TABLES.consumer_inflation == pytest.approx(sum(consumer) / 15, rel=1e-12)
        assert WORKSHOP_2016_TABLES.producer_inflation == pytest.approx(sum(producer) / 15, rel=1e-12)

    def test_bands_and_steps_equal_the_sheet(self):
        t = WORKSHOP_2016_TABLES
        assert [t.price_band, t.price_band] == TABLES["price_band"]
        assert list(t.other_expense_band) == TABLES["other_expense_band"]
        assert t.tax_rate_jitter == TABLES["tax_rate_jitter"]
        assert [t.communication_share, t.communication_share] == TABLES["communication_shares"]
        assert t.salary_burden_divisor == TABLES["salary_burden_divisor"]
        assert t.consumer_inflation_step == TABLES["consumer_inflation_step"]
        assert t.producer_inflation_step == TABLES["producer_inflation_step"]


class TestIntermediateValues:
    def test_ranges_of_the_random_cells(self):
        bounds = draw_bounds(WORKSHOP_ANSWERS)
        assert list(bounds.demand) == MID["demand_bounds"]
        assert [bounds.price[0], bounds.price[2]] == MID["price_bounds"]
        assert bounds.price[1] == ANSWERS["price"]
        assert list(bounds.other_expenses) == pytest.approx(MID["other_expense_bounds"], rel=REL)
        assert bounds.receivable_days == (1, 10)
        assert bounds.payable_days == (15, 60)
        assert bounds.inventory_days == (10, 20)

    def test_monthly_payroll_by_area(self):
        payroll = monthly_payroll(WORKSHOP_ANSWERS)
        assert [payroll[a] for a in ("production", "admin", "sales")] == pytest.approx(MID["salaries_by_area"], rel=REL)

    def test_salary_index(self):
        assert salary_index(WORKSHOP_ANSWERS) == pytest.approx(MID["salary_index"], rel=REL)

    def test_distribution_margin_of_both_channel_types(self):
        from dataclasses import replace

        assert channel_margin(WORKSHOP_ANSWERS) == pytest.approx(MID["direct_margin"], rel=REL)
        indirect = replace(WORKSHOP_ANSWERS, distribution="indirect")
        assert channel_margin(indirect) == pytest.approx(MID["indirect_margin"], rel=REL)

    def test_the_cached_draws_lie_inside_the_ranges(self):
        bounds = draw_bounds(WORKSHOP_ANSWERS)
        assert all(bounds.demand[0] <= d <= bounds.demand[1] for d in DRAWS["demand"])
        assert all(bounds.price[0] <= p <= bounds.price[2] for p in DRAWS["price"])
        for name in ("other_admin_expenses", "other_sales_expenses"):
            assert all(bounds.other_expenses[0] <= x <= bounds.other_expenses[1] for x in DRAWS[name])
        assert DRAWS["tax_rate"][0] == ANSWERS["tax_rate"]
        assert all(ANSWERS["tax_rate"] <= r <= ANSWERS["tax_rate"] + 0.05 for r in DRAWS["tax_rate"][1:])


class TestSamplerRefusesWhatTheWorkbookCannotCompute:
    def test_a_range_of_demand_that_reaches_zero_is_rejected(self):
        """Communication cost is scaled by demand over first-year demand: zero would divide by zero."""
        from dataclasses import replace

        answers = replace(WORKSHOP_ANSWERS, target_market=100, penetration_min=0.0, penetration_max=0.01)
        assert draw_bounds(answers).demand == (0, 1)
        with pytest.raises(ValueError, match="lowest possible demand is zero"):
            sample_workshop_draws(answers, np.random.default_rng(1))

    def test_bounds_of_other_expenses_with_no_whole_number_between_them_are_rejected(self):
        from dataclasses import replace

        answers = replace(
            WORKSHOP_ANSWERS, staff={}, assets=[WorkshopAsset("computers", 15.0)], asset_shares=(0.0, 1.0, 0.0)
        )
        assert draw_bounds(answers).other_expenses == pytest.approx((0.05, 0.25))
        with pytest.raises(ValueError, match="no whole number between the bounds"):
            sample_workshop_draws(answers, np.random.default_rng(1))

    def test_every_sampled_value_lies_inside_its_bounds(self):
        bounds = draw_bounds(WORKSHOP_ANSWERS)
        rng = np.random.default_rng(3)
        for _ in range(200):
            draws = sample_workshop_draws(WORKSHOP_ANSWERS, rng)
            for value in (*draws.other_admin_expenses, *draws.other_sales_expenses):
                assert bounds.other_expenses[0] <= value <= bounds.other_expenses[1]
            assert all(bounds.demand[0] <= d <= bounds.demand[1] for d in draws.demand)


CHAIN_INPUTS = {name: item["value"] for name, item in CHAIN["inputs"].items()}
POLICY_FIELDS = {"receivable_days", "receivable_share", "inventory_days", "payable_days", "payable_share"}


class TestChainInputsFromTheQuestionnaire:
    def test_all_24_recorded_chain_inputs_are_covered(self):
        assert len(CHAIN_INPUTS) == 24

    @pytest.mark.parametrize("name", sorted(CHAIN_INPUTS))
    def test_chain_input_equals_the_value_excel_cached(self, name):
        if name == "loan_years":
            value = WORKSHOP_ANSWERS.years
        elif name in POLICY_FIELDS:
            value = getattr(PLAN_INPUTS.working_capital_policy, name)
        else:
            value = getattr(PLAN_INPUTS, name)
        assert value == pytest.approx(CHAIN_INPUTS[name], rel=REL)

    def test_truncation_follows_excel_on_a_product_that_falls_just_below_an_integer(self):
        """Year 4: 40330 x 0.39999999999999997 = 16131.999999999998, and the sheet shows 16132."""
        assert ANSWERS["variable_cost_share"] != 0.4
        assert PLAN_INPUTS.variable_cost[3] == 16132 * DRAWS["demand"][3]

    def test_net_present_value_from_the_panel_answers(self):
        plan = financial_plan(PLAN_INPUTS, WORKBOOK_2016)
        assert plan.net_present_value == pytest.approx(CHAIN["outputs"]["net_present_value"]["values"], rel=REL)


ITERATIONS = 2000


@pytest.fixture(scope="module")
def result():
    return simulate(
        lambda rng: workshop_plan_inputs(WORKSHOP_ANSWERS, sample_workshop_draws(WORKSHOP_ANSWERS, rng)),
        iterations=ITERATIONS,
        seed=20161,
        convention=WORKBOOK_2016,
    )


class TestSimulationAgainstTheStoredIterations:
    """The workbook stored 500 iterations. A port with the same distributions must agree within sampling error."""

    STORED = RECORD["simulation"]

    def test_stored_summary_matches_the_panel_cells(self):
        panel = self.STORED["panel_cells"]
        assert self.STORED["iterations"] == 500
        assert self.STORED["mean"] == pytest.approx(panel["Panel!W30"], rel=1e-12)
        assert self.STORED["population_std"] == pytest.approx(panel["Panel!X30"], rel=1e-12)
        assert self.STORED["share_positive"] == pytest.approx(panel["Panel!Z30"], rel=1e-12)

    def test_mean_net_present_value_within_four_standard_errors(self, result):
        std = self.STORED["population_std"]
        standard_error = std * np.sqrt(1 / self.STORED["iterations"] + 1 / ITERATIONS)
        assert abs(result.summary()["npv_mean"] - self.STORED["mean"]) < 4 * standard_error

    def test_dispersion_within_fifteen_percent(self, result):
        assert result.summary()["npv_std"] == pytest.approx(self.STORED["population_std"], rel=0.15)

    def test_share_of_positive_outcomes_within_four_standard_errors(self, result):
        p = self.STORED["share_positive"]
        standard_error = np.sqrt(p * (1 - p) * (1 / self.STORED["iterations"] + 1 / ITERATIONS))
        assert abs(result.summary()["share_npv_positive"] - p) < 4 * standard_error

    def test_same_seed_gives_the_same_result(self, result):
        again = simulate(
            lambda rng: workshop_plan_inputs(WORKSHOP_ANSWERS, sample_workshop_draws(WORKSHOP_ANSWERS, rng)),
            iterations=50,
            seed=20161,
            convention=WORKBOOK_2016,
        )
        assert np.array_equal(again.net_present_value, result.net_present_value[:50])
