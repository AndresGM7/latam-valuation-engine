"""Tests for the structured case files and the pipeline that evaluates them."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from src.core.valuation.cases import (
    PATH_INPUTS,
    REQUIRED_INPUTS,
    Case,
    Datum,
    evaluate_case,
    list_cases,
    load_case,
    load_sources,
    project_fcf,
)

FACT = {"kind": "fact", "source": "s", "locator": "cell A1", "as_of": date(2023, 12, 31)}
ASSUMPTION = {"kind": "assumption", "note": "test parameter"}


def _minimal_case(**overrides) -> dict:
    """A synthetic case with round numbers. It describes no real company."""
    inputs = {
        "revenue_base": {"value": 1000.0, "unit": "m", **FACT},
        "revenue_growth_pct": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "ebitda_margin_pct": {"value": 30.0, "unit": "%", **ASSUMPTION},
        "da_pct_of_revenue": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "capex_annual": {"value": 50.0, "unit": "m", **ASSUMPTION},
        "wc_pct_of_revenue_change": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "tax_rate_pct": {"value": 25.0, "unit": "%", **ASSUMPTION},
        "terminal_growth_pct": {"value": 2.0, "unit": "%", **ASSUMPTION},
        "total_debt": {"value": 400.0, "unit": "m", **FACT},
        "cash": {"value": 100.0, "unit": "m", **FACT},
        "shares_outstanding_m": {"value": 100.0, "unit": "m shares", **FACT},
        "price_per_share": {"value": 16.0, "unit": "per share", **FACT},
        "risk_free_rate_pct": {"value": 4.0, "unit": "%", **FACT},
        "beta_unlevered": {"value": 1.0, "unit": "beta", **FACT},
        "sovereign_default_spread_pct": {"value": 2.0, "unit": "%", **FACT},
        "equity_risk_premium_pct": {"value": 6.0, "unit": "%", **FACT},
    }
    case = {
        "case_id": "synthetic",
        "company": "Synthetic Co.",
        "country": "US",
        "sector": "none",
        "valuation_date": date(2023, 12, 29),
        "currency": "USD",
        "unit": "USD millions",
        "price_basis": "nominal",
        "share_unit": "share",
        "wacc_path": "A",
        "inputs": inputs,
    }
    case.update(overrides)
    return case


class TestDatumProvenance:
    def test_fact_without_source_is_rejected(self):
        with pytest.raises(ValidationError, match="a fact needs"):
            Datum(value=1.0, unit="m", kind="fact")

    def test_assumption_without_note_is_rejected(self):
        with pytest.raises(ValidationError, match="an assumption needs"):
            Datum(value=1.0, unit="m", kind="assumption")

    def test_pending_datum_must_say_what_is_left_to_verify(self):
        with pytest.raises(ValidationError, match="pending datum needs"):
            Datum(value=1.0, unit="m", status="pending", **FACT)

    def test_unknown_field_is_rejected(self):
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            Datum(value=1.0, unit="m", page=3, **FACT)


class TestCaseStructure:
    def test_missing_required_input_is_rejected(self):
        raw = _minimal_case()
        del raw["inputs"]["cash"]
        with pytest.raises(ValidationError, match="lacks inputs"):
            Case(**raw)

    def test_unverified_reference_cannot_be_an_input(self):
        raw = _minimal_case()
        raw["inputs"]["capex_annual"] = {
            "value": 50.0, "unit": "m", "kind": "unverified_reference", "note": "broker X",
        }
        with pytest.raises(ValidationError, match="cannot enter a calculation"):
            Case(**raw)

    def test_declared_conversion_is_applied(self):
        raw = _minimal_case()
        raw["inputs"]["fx"] = {"value": 4.0, "unit": "local per USD", **FACT}
        raw["inputs"]["revenue_base"] = {"value": 4000.0, "unit": "local m", "divide_by": "fx", **FACT}
        assert Case(**raw).value("revenue_base") == pytest.approx(1000.0)

    def test_conversion_needs_both_inflation_inputs(self):
        raw = _minimal_case()
        raw["inputs"]["inflation_rate_currency_pct"] = {"value": 2.0, "unit": "%", **ASSUMPTION}
        with pytest.raises(ValidationError, match="both inflation inputs"):
            Case(**raw)


class TestPipelineAgainstHandCalculation:
    """The synthetic case is small enough to recompute by hand."""

    def test_projection_first_year(self):
        p = project_fcf(Case(**_minimal_case()))
        # revenue 1,100; EBITDA 330; D&A 110; EBIT 220; NOPAT 165
        # working capital 10% of (1,100 - 1,000) = 10; FCF = 165 + 110 - 50 - 10
        assert p["revenue"][0] == pytest.approx(1100.0)
        assert p["nopat"][0] == pytest.approx(165.0)
        assert p["wc_change"][0] == pytest.approx(10.0)
        assert p["fcf"][0] == pytest.approx(215.0)

    def test_capital_structure_and_wacc(self):
        r = evaluate_case(Case(**_minimal_case()))
        # market cap 1,600; D/V = 400 / 2,000 = 20%; D/E = 0.25
        # levered beta = 1 + 0.75 * 0.25 = 1.1875; Ke = 4 + 1.1875 * 6 = 11.125
        # Kd = 4 + 2 = 6, after tax 4.5; WACC = 0.8 * 11.125 + 0.2 * 4.5 = 9.8
        assert r.market_cap == pytest.approx(1600.0)
        assert r.debt_to_total_capital_pct == pytest.approx(20.0)
        assert r.wacc.cost_of_equity_pct == pytest.approx(11.125)
        assert r.wacc.wacc_pct == pytest.approx(9.8)
        assert r.discount_rate_pct == pytest.approx(9.8)

    def test_equity_bridge_and_value_per_share(self):
        r = evaluate_case(Case(**_minimal_case()))
        assert r.dcf.equity_value == pytest.approx(r.dcf.enterprise_value - (400.0 - 100.0))
        assert r.value_per_share == pytest.approx(r.dcf.equity_value / 100.0)

    def test_discount_rate_is_restated_when_inflation_inputs_are_given(self):
        raw = _minimal_case()
        raw["inputs"]["inflation_rate_currency_pct"] = {"value": 2.0, "unit": "%", **ASSUMPTION}
        raw["inputs"]["inflation_case_currency_pct"] = {"value": 5.0, "unit": "%", **ASSUMPTION}
        r = evaluate_case(Case(**raw))
        assert r.discount_rate_pct == pytest.approx((1.098 * 1.05 / 1.02 - 1.0) * 100.0)


class TestShippedCaseFiles:
    def test_three_cases_are_shipped(self):
        assert list_cases() == ["ecopetrol_fy2023", "walmex_fy2023", "ypf_fy2023"]

    @pytest.mark.parametrize("case_id", ["ecopetrol_fy2023", "walmex_fy2023", "ypf_fy2023"])
    def test_every_cited_source_is_registered(self, case_id):
        case = load_case(case_id)
        assert case.source_ids() <= set(load_sources())

    @pytest.mark.parametrize("case_id", ["ecopetrol_fy2023", "walmex_fy2023", "ypf_fy2023"])
    def test_no_input_is_dated_after_the_valuation_month(self, case_id):
        """Inputs of a year-end 2023 scenario come from that date or the January 2024 editions."""
        case = load_case(case_id)
        for name, datum in case.inputs.items():
            if datum.as_of is not None:
                assert datum.as_of <= date(2024, 1, 31), f"{name} is dated {datum.as_of}"

    @pytest.mark.parametrize("case_id", ["ecopetrol_fy2023", "walmex_fy2023", "ypf_fy2023"])
    def test_references_do_not_enter_the_result(self, case_id):
        case = load_case(case_id)
        without = case.model_copy(update={"references": {}})
        assert evaluate_case(without).value_per_share == evaluate_case(case).value_per_share

    def test_pending_items_are_exactly_the_known_ones(self):
        pending = {
            (case_id, section, name)
            for case_id in list_cases()
            for section, group in (
                ("inputs", load_case(case_id).inputs),
                ("context", load_case(case_id).context),
            )
            for name, datum in group.items()
            if datum.status == "pending"
        }
        assert pending == {
            ("ecopetrol_fy2023", "context", "ordinary_shares_per_ads"),
            ("ypf_fy2023", "inputs", "price_per_share"),
        }

    def test_required_input_names_are_stable(self):
        assert "sovereign_default_spread_pct" in REQUIRED_INPUTS
        assert PATH_INPUTS == {
            "A": ("equity_risk_premium_pct",),
            "B": ("mature_erp_pct", "country_risk_premium_pct"),
        }
