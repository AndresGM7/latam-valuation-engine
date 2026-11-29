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
    check_sources,
    evaluate_case,
    list_cases,
    load_case,
    load_sources,
    project_fcf,
)

# Any registered source id works for the synthetic case; this one has no publication date.
FACT = {"kind": "fact", "source": "us_treasury_par_yield_curve", "locator": "cell A1", "as_of": date(2023, 12, 31)}
ASSUMPTION = {"kind": "assumption", "note": "test parameter"}


def _minimal_case(**overrides) -> dict:
    """A synthetic case with round numbers. It describes no real company."""
    inputs = {
        "revenue_base": {"value": 1000.0, "unit": "USD m", **FACT},
        "revenue_growth_pct": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "ebitda_margin_pct": {"value": 30.0, "unit": "%", **ASSUMPTION},
        "da_pct_of_revenue": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "capex_annual": {"value": 50.0, "unit": "USD m", **ASSUMPTION},
        "wc_pct_of_revenue_change": {"value": 10.0, "unit": "%", **ASSUMPTION},
        "tax_rate_pct": {"value": 25.0, "unit": "%", **ASSUMPTION},
        "terminal_growth_pct": {"value": 2.0, "unit": "%", **ASSUMPTION},
        "total_debt": {"value": 400.0, "unit": "USD m", **FACT},
        "cash": {"value": 100.0, "unit": "USD m", **FACT},
        "shares_outstanding_m": {"value": 100.0, "unit": "m shares", **FACT},
        "price_per_share": {"value": 16.0, "unit": "USD per share", **FACT},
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
        "price_date": date(2023, 12, 29),
        "information_as_of": date(2024, 4, 30),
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
            "value": 50.0, "unit": "USD m", "kind": "unverified_reference", "note": "broker X",
        }
        with pytest.raises(ValidationError, match="cannot enter a calculation"):
            Case(**raw)

    def test_declared_conversion_is_applied(self):
        raw = _minimal_case()
        raw["inputs"]["fx"] = {"value": 4.0, "unit": "local per USD", **FACT}
        raw["inputs"]["revenue_base"] = {"value": 4000.0, "unit": "local m", "divide_by": "fx", **FACT}
        assert Case(**raw).value("revenue_base") == pytest.approx(1000.0)

    def test_input_the_calculation_does_not_use_is_rejected(self):
        """A declared `size_premium_pct` would otherwise be silently ignored."""
        raw = _minimal_case()
        raw["inputs"]["size_premium_pct"] = {"value": 5.0, "unit": "%", **ASSUMPTION}
        with pytest.raises(ValidationError, match="does not use"):
            Case(**raw)

    def test_unused_input_cannot_hide_as_its_own_divisor(self):
        raw = _minimal_case()
        raw["inputs"]["unused_bonus"] = {"value": 5.0, "unit": "%", "divide_by": "unused_bonus", **ASSUMPTION}
        with pytest.raises(ValidationError, match="does not use"):
            Case(**raw)

    def test_amount_in_another_currency_needs_a_declared_conversion(self):
        """A peso amount without `divide_by` would be subtracted as if it were dollars."""
        raw = _minimal_case()
        raw["inputs"]["non_controlling_interests"] = {"value": 24_545_853.0, "unit": "COP millions", **FACT}
        with pytest.raises(ValidationError, match="declare its conversion"):
            Case(**raw)

    def test_case_mutated_after_validation_is_checked_again_on_evaluation(self):
        case = Case(**_minimal_case())
        case.inputs["cash"].status = "pending"
        case.inputs["cash"].note = "not confirmed"
        with pytest.raises(ValidationError, match="pending verification"):
            evaluate_case(case)

    def test_source_swapped_after_loading_is_checked_again_on_evaluation(self):
        """A 2026 source cannot enter a case whose information date is in 2024."""
        case = Case(**_minimal_case())
        case.inputs["cash"].source = "damodaran_ctryprem_jan2026"
        with pytest.raises(ValueError, match="published after"):
            evaluate_case(case)

    def test_unregistered_source_is_rejected_on_evaluation(self):
        case = Case(**_minimal_case())
        case.inputs["cash"].source = "no_such_source"
        with pytest.raises(ValueError, match="unknown sources"):
            evaluate_case(case)

    def test_pending_input_needs_explicit_acceptance(self):
        raw = _minimal_case()
        raw["inputs"]["price_per_share"] = {
            "value": 16.0, "unit": "USD per share", "status": "pending", "note": "unit not confirmed", **FACT,
        }
        with pytest.raises(ValidationError, match="pending verification"):
            Case(**raw)
        raw["accepted_pending_inputs"] = ["price_per_share"]
        assert Case(**raw).value("price_per_share") == 16.0

    def test_accepted_pending_list_cannot_name_verified_inputs(self):
        raw = _minimal_case(accepted_pending_inputs=["cash"])
        with pytest.raises(ValidationError, match="not pending"):
            Case(**raw)

    def test_figure_dated_after_the_information_date_is_rejected(self):
        raw = _minimal_case()
        raw["inputs"]["cash"] = {
            "value": 100.0, "unit": "USD m", "kind": "fact", "source": "us_treasury_par_yield_curve", "locator": "cell",
            "as_of": date(2024, 6, 30),
        }
        with pytest.raises(ValidationError, match="dated after"):
            Case(**raw)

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

    def test_non_controlling_interests_are_deducted_from_equity(self):
        raw = _minimal_case()
        base = evaluate_case(Case(**raw))
        raw["inputs"]["non_controlling_interests"] = {"value": 50.0, "unit": "USD m", **FACT}
        r = evaluate_case(Case(**raw))
        assert r.equity_value_to_shareholders == pytest.approx(base.dcf.equity_value - 50.0)
        assert r.value_per_share == pytest.approx(base.value_per_share - 0.5)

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

    @pytest.mark.parametrize(
        ("case_id", "published"),
        [
            ("ecopetrol_fy2023", date(2024, 4, 18)),
            ("ypf_fy2023", date(2024, 4, 25)),
            ("walmex_fy2023", date(2024, 4, 29)),
        ],
    )
    def test_cases_declare_they_are_retrospective(self, case_id, published):
        """The FY2023 statements were published after the 2023-12-29 price date.

        `information_as_of` must be the publication date of the company report,
        the latest source each case uses.
        """
        case = load_case(case_id)
        assert case.price_date == date(2023, 12, 29)
        assert case.information_as_of == published

    @pytest.mark.parametrize("case_id", ["ecopetrol_fy2023", "walmex_fy2023", "ypf_fy2023"])
    def test_information_date_before_a_source_was_published_is_rejected(self, case_id):
        """`information_as_of` is checked against the publication date of every cited source."""
        case = load_case(case_id)
        too_early = case.model_copy(update={"information_as_of": date(2024, 2, 1)})
        with pytest.raises(ValueError, match="published after"):
            check_sources(too_early)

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
        assert load_case("ypf_fy2023").accepted_pending_inputs == ["price_per_share"]
        assert load_case("ecopetrol_fy2023").accepted_pending_inputs == []

    def test_required_input_names_are_stable(self):
        assert "sovereign_default_spread_pct" in REQUIRED_INPUTS
        assert PATH_INPUTS == {
            "A": ("equity_risk_premium_pct",),
            "B": ("mature_erp_pct", "country_risk_premium_pct"),
        }
