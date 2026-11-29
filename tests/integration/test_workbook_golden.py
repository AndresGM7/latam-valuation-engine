"""Golden test: the Python port reproduces one fixed run of the original workbook.

`tests/golden/workbook_run_483542c4.json` records the inputs and outputs of the
chain Credito -> PyG -> KTNO -> FCL as cached in the workbook file whose SHA-256
starts with 483542c4. The workbook itself is not in the repository. Before being
accepted, every recorded output was recomputed from the recorded inputs with
arithmetic written from the cell formulas, independently of Excel and of this
port (largest relative difference: about 1e-15; see the record).

The port must match under the `WORKBOOK_2016` convention, which reproduces the
workbook including its three departures from a textbook free cash flow.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.core.financiero import (
    TEXTBOOK,
    WORKBOOK_2016,
    PlanInputs,
    WorkingCapitalPolicy,
    financial_plan,
)

RECORD = json.loads(
    (Path(__file__).resolve().parents[1] / "golden" / "workbook_run_483542c4.json").read_text(encoding="utf-8")
)
INPUTS = {name: item["value"] for name, item in RECORD["inputs"].items()}
OUTPUTS = {name: item["values"] for name, item in RECORD["outputs"].items()}
REL, ABS = RECORD["tolerance"]["relative"], RECORD["tolerance"]["absolute"]

YEARLY = (
    "revenue", "variable_cost", "production_salaries", "production_depreciation", "admin_salaries",
    "admin_depreciation", "other_admin_expenses", "sales_salaries", "distribution_channels",
    "communication_channels", "sales_depreciation", "other_sales_expenses", "tax_rate",
)
PLAN_INPUTS = PlanInputs(
    **{name: INPUTS[name] for name in YEARLY},
    working_capital_policy=WorkingCapitalPolicy(
        receivable_days=INPUTS["receivable_days"],
        receivable_share=INPUTS["receivable_share"],
        inventory_days=INPUTS["inventory_days"],
        payable_days=INPUTS["payable_days"],
        payable_share=INPUTS["payable_share"],
    ),
    initial_capex=INPUTS["initial_capex"],
    debt_share=INPUTS["debt_share"],
    loan_rate=INPUTS["loan_rate"],
    cost_of_equity=INPUTS["cost_of_equity"],
    terminal_growth=INPUTS["terminal_growth"],
)
PLAN = financial_plan(PLAN_INPUTS, WORKBOOK_2016)


def close(value, expected) -> bool:
    return value == pytest.approx(expected, rel=REL, abs=ABS)


class TestRecord:
    def test_record_identifies_the_workbook_and_the_run(self):
        assert RECORD["workbook"]["sha256"].startswith("483542c4")
        assert "last recalculation" in RECORD["workbook"]["run"]
        assert RECORD["independent_recomputation"]["largest_relative_difference"] < REL

    def test_loan_term_equals_the_projected_years(self):
        assert INPUTS["loan_years"] == len(INPUTS["revenue"]) == 5

    def test_every_output_carries_its_cells_and_formula(self):
        for name, item in RECORD["outputs"].items():
            assert item["cells"] and item["formula"], name


class TestCreditSheet:
    def test_loan_size_and_payment(self):
        assert close(PLAN.debt, OUTPUTS["credit_principal"])
        assert close(PLAN.schedule[1].payment, OUTPUTS["credit_payment"])

    def test_schedule(self):
        rows = PLAN.schedule[1:]
        assert close([r.balance for r in rows], OUTPUTS["credit_balance"])
        assert close([r.interest for r in rows], OUTPUTS["credit_interest"])
        assert close([r.principal for r in rows], OUTPUTS["credit_principal_repaid"])


class TestIncomeStatementSheet:
    @pytest.mark.parametrize(
        "line",
        ["gross_profit", "admin_expenses", "sales_expenses", "operating_profit", "profit_before_tax",
         "taxes", "net_income"],
    )
    def test_line(self, line):
        assert close(getattr(PLAN.statement, line), OUTPUTS[line])


class TestWorkingCapitalSheet:
    @pytest.mark.parametrize("line", ["receivables", "inventory", "payables", "net_working_capital"])
    def test_balance(self, line):
        assert close(getattr(PLAN.working_capital, line), OUTPUTS[line])

    def test_increments_including_the_final_recovery(self):
        assert close(PLAN.working_capital.increments, OUTPUTS["working_capital_increments"])


class TestFreeCashFlowSheet:
    @pytest.mark.parametrize(
        ("attribute", "output"),
        [
            ("ebitda", "ebitda"),
            ("taxes", "fcl_taxes"),
            ("gross_cash_flow", "gross_cash_flow"),
            ("working_capital_increment", "fcl_working_capital_increment"),
            ("operating_cash_flow", "operating_cash_flow"),
            ("free_cash_flow", "free_cash_flow"),
        ],
    )
    def test_line(self, attribute, output):
        assert close(getattr(PLAN.cash_flow, attribute), OUTPUTS[output])

    def test_capital_structure_and_wacc(self):
        assert close(PLAN.debt, OUTPUTS["debt"])
        assert close(PLAN.equity, OUTPUTS["equity"])
        assert close(PLAN.wacc, OUTPUTS["wacc"])

    def test_perpetuity_and_valuation_series(self):
        assert close(PLAN.perpetuity, OUTPUTS["perpetuity"])
        assert close(PLAN.investor_cash_flow, OUTPUTS["investor_cash_flow"])
        assert close(PLAN.project_flows_with_perpetuity, OUTPUTS["project_flows_with_perpetuity"])
        assert close(PLAN.investor_flows_with_perpetuity, OUTPUTS["investor_flows_with_perpetuity"])

    def test_net_present_value_includes_the_perpetuity(self):
        assert close(PLAN.net_present_value, OUTPUTS["net_present_value"])


class TestInternalRateOfReturn:
    def test_no_admissible_rate_where_excel_shows_an_error(self):
        """Excel's IRR returned #NUM! for both series of this run."""
        assert set(RECORD["excel_irr_cells"].values()) >= {"#NUM!"}
        assert PLAN.project_irr.status == "none" and PLAN.project_irr.rate is None
        assert PLAN.investor_irr.status == "none" and PLAN.investor_irr.rate is None

    def test_both_series_change_sign_more_than_once(self):
        assert PLAN.project_irr.sign_changes == 2
        assert PLAN.investor_irr.sign_changes == 4


class TestTextbookConventionOnTheSameInputs:
    """The default convention gives different numbers; the differences are the three documented ones."""

    TEXT = financial_plan(PLAN_INPUTS, TEXTBOOK)

    def test_ebitda_excludes_the_loan_principal(self):
        principal = [row.principal for row in PLAN.schedule[1:]]
        difference = [w - t for w, t in zip(PLAN.cash_flow.ebitda[1:], self.TEXT.cash_flow.ebitda[1:], strict=True)]
        assert close(difference, principal)

    def test_taxes_are_operating_taxes(self):
        expected = [0.0] + [
            max(op, 0.0) * rate
            for op, rate in zip(self.TEXT.statement.operating_profit, INPUTS["tax_rate"], strict=True)
        ]
        assert close(self.TEXT.cash_flow.taxes, expected)

    def test_working_capital_is_recovered_in_the_last_year(self):
        assert PLAN.cash_flow.working_capital_increment[-1] == 0.0
        assert close(self.TEXT.cash_flow.working_capital_increment[-1], OUTPUTS["working_capital_increments"][-1])
