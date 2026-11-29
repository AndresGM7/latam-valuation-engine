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


class TestRecordIsInternallyConsistent:
    """The recorded outputs follow from the recorded inputs through the quoted formulas.

    Plain arithmetic written from the cell formulas, without using the port. It
    is the check that was run before the record was accepted, kept here so the
    record cannot be altered without a test failing.
    """

    n = 5

    FORMULAS = {
        "credit_principal": "FCL!D26",
        "credit_payment": "=+PMT(C6,C5,-C4)",
        "credit_balance": "=+C16-F17",
        "credit_interest": "=+C16*$C$6",
        "credit_principal_repaid": "=+D17-E17",
        "gross_profit": "=+C6-SUM(C7:C9)",
        "admin_expenses": "=+SUM(C13:C15)",
        "sales_expenses": "=+SUM(C18:C22)",
        "operating_profit": "=+C10-C12-C17",
        "profit_before_tax": "=+C23-C25",
        "taxes": "=+IF(C26<=0,0,C26*'Patrones-CANVAS'!C6)",
        "net_income": "=+C26-C28",
        "receivables": "=+(D5*D14)/(360/D9)",
        "inventory": "=+D6/(360/D11)",
        "payables": "=+(D6*D15)/(360/D10)",
        "net_working_capital": "=+D18+D19-D20",
        "working_capital_increments": "=+E21-C24",
        "ebitda": "=+PyG!C23+'Patrones-CANVAS'!G50+Credito!C25",
        "fcl_taxes": "=+PyG!C28",
        "gross_cash_flow": "=+D5-D6",
        "fcl_working_capital_increment": "=+KTNO!H23*0",
        "operating_cash_flow": "=+D8-D9",
        "free_cash_flow": "=+C11+C12",
        "debt": "=-C26*$C$14",
        "equity": "=-C27*$C$14",
        "wacc": "=+(K20*L20*(1-M20))+(K21*L21)",
        "perpetuity": "=+C21/(K17-C20)",
        "investor_cash_flow": "=+D30+D31-D32+D33-D34",
        "project_flows_with_perpetuity": "=+H30+$F$19",
        "investor_flows_with_perpetuity": "=+H35+F19",
        "net_present_value": "=+NPV(K17,D38:H38)+C38",
    }

    def test_every_quoted_formula_is_the_one_recomputed_here(self):
        quoted = {name: item["formula"] for name, item in RECORD["outputs"].items()}
        assert quoted == self.FORMULAS

    def test_every_recorded_output_is_recomputed_by_this_class(self):
        """Each test below appends the outputs it recomputes; together they must cover the record."""
        covered = {
            "receivables", "inventory", "payables", "net_working_capital", "working_capital_increments",
            "credit_principal", "credit_payment", "credit_balance", "credit_interest", "credit_principal_repaid",
            "debt", "equity", "gross_profit", "admin_expenses", "sales_expenses", "operating_profit",
            "profit_before_tax", "taxes", "net_income", "ebitda", "fcl_taxes", "gross_cash_flow",
            "fcl_working_capital_increment", "operating_cash_flow", "free_cash_flow", "wacc", "perpetuity",
            "investor_cash_flow", "project_flows_with_perpetuity", "investor_flows_with_perpetuity",
            "net_present_value",
        }
        assert covered == set(RECORD["outputs"])

    def test_working_capital_sheet(self):
        i = INPUTS
        cxc = [i["revenue"][t] * i["receivable_share"] / (360 / i["receivable_days"]) for t in range(self.n)]
        inv = [i["variable_cost"][t] / (360 / i["inventory_days"]) for t in range(self.n)]
        cxp = [i["variable_cost"][t] * i["payable_share"] / (360 / i["payable_days"]) for t in range(self.n)]
        ktno = [cxc[t] + inv[t] - cxp[t] for t in range(self.n)]
        assert close(cxc, OUTPUTS["receivables"])
        assert close(inv, OUTPUTS["inventory"])
        assert close(cxp, OUTPUTS["payables"])
        assert close(ktno, OUTPUTS["net_working_capital"])
        increments = [ktno[0]] + [ktno[t] - ktno[t - 1] for t in range(1, self.n)] + [-ktno[-1]]
        assert close(increments, OUTPUTS["working_capital_increments"])

    def test_loan_sheet(self):
        debt = INPUTS["debt_share"] * (INPUTS["initial_capex"] + OUTPUTS["working_capital_increments"][0])
        rate = INPUTS["loan_rate"]
        payment = debt * rate / (1 - (1 + rate) ** -self.n)
        assert close(debt, OUTPUTS["credit_principal"])
        assert close(debt, OUTPUTS["debt"])
        assert close(debt / INPUTS["debt_share"] * (1 - INPUTS["debt_share"]), OUTPUTS["equity"])
        assert close(payment, OUTPUTS["credit_payment"])
        balance, interest, principal, balances = debt, [], [], []
        for _ in range(self.n):
            interest.append(balance * rate)
            principal.append(payment - interest[-1])
            balance -= principal[-1]
            balances.append(balance)
        assert close(interest, OUTPUTS["credit_interest"])
        assert close(principal, OUTPUTS["credit_principal_repaid"])
        assert close(balances, OUTPUTS["credit_balance"])

    def test_income_statement_sheet(self):
        i, o = INPUTS, OUTPUTS
        for t in range(self.n):
            gross = i["revenue"][t] - (
                i["variable_cost"][t] + i["production_salaries"][t] + i["production_depreciation"][t]
            )
            admin = i["admin_salaries"][t] + i["admin_depreciation"][t] + i["other_admin_expenses"][t]
            sales = (
                i["sales_salaries"][t] + i["distribution_channels"][t] + i["communication_channels"][t]
                + i["sales_depreciation"][t] + i["other_sales_expenses"][t]
            )
            assert close(gross, o["gross_profit"][t])
            assert close(admin, o["admin_expenses"][t])
            assert close(sales, o["sales_expenses"][t])
            operating = gross - admin - sales
            before_tax = operating - o["credit_interest"][t]
            taxes = 0.0 if before_tax <= 0 else before_tax * i["tax_rate"][t]
            assert close(operating, o["operating_profit"][t])
            assert close(before_tax, o["profit_before_tax"][t])
            assert close(taxes, o["taxes"][t])
            assert close(before_tax - taxes, o["net_income"][t])

    def test_cash_flow_sheet_and_valuation(self):
        i, o = INPUTS, OUTPUTS
        depreciation = [
            i["production_depreciation"][t] + i["admin_depreciation"][t] + i["sales_depreciation"][t]
            for t in range(self.n)
        ]
        ebitda = [0.0] + [
            o["operating_profit"][t] + depreciation[t] + o["credit_principal_repaid"][t] for t in range(self.n)
        ]
        increments = o["working_capital_increments"][: self.n] + [0.0]
        taxes = [0.0] + o["taxes"]
        gross_flow = [ebitda[t] - taxes[t] for t in range(self.n + 1)]
        operating_flow = [gross_flow[t] - increments[t] for t in range(self.n + 1)]
        fcl = list(operating_flow)
        fcl[0] -= i["initial_capex"]
        assert close(ebitda, o["ebitda"])
        assert close(taxes, o["fcl_taxes"])
        assert close(gross_flow, o["gross_cash_flow"])
        assert close(increments, o["fcl_working_capital_increment"])
        assert close(operating_flow, o["operating_cash_flow"])
        assert close(fcl, o["free_cash_flow"])
        investor = [fcl[0] + o["debt"]] + [
            fcl[t] - o["credit_interest"][t - 1] + o["credit_interest"][t - 1] * i["tax_rate"][t - 1]
            - o["credit_principal_repaid"][t - 1]
            for t in range(1, self.n + 1)
        ]
        assert close(investor, o["investor_cash_flow"])
        wacc = i["debt_share"] * i["loan_rate"] * (1 - i["tax_rate"][0]) + (1 - i["debt_share"]) * i["cost_of_equity"]
        perpetuity = fcl[-1] * (1 + i["terminal_growth"]) / (wacc - i["terminal_growth"])
        series = fcl[:-1] + [fcl[-1] + perpetuity]
        npv = series[0] + sum(series[t] / (1 + wacc) ** t for t in range(1, self.n + 1))
        assert close(wacc, o["wacc"])
        assert close(perpetuity, o["perpetuity"])
        assert close(series, o["project_flows_with_perpetuity"])
        assert close(investor[:-1] + [investor[-1] + perpetuity], o["investor_flows_with_perpetuity"])
        assert close(npv, o["net_present_value"])
