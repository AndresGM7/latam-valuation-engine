"""API routes of the questionnaire, run against the country files shipped in data/countries/."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.core.canvas.analysis import DISCLAIMER

CLIENT = TestClient(app)
EXAMPLE = json.loads(
    (Path(__file__).resolve().parents[2] / "examples" / "questionnaire_lunch_shop_co.json").read_text(encoding="utf-8")
)


def post(body: dict, **params):
    return CLIENT.post("/api/v1/canvas/plan", json=body, params=params)


class TestPlanRoute:
    def test_example_returns_the_plan_in_the_currency_of_the_country(self):
        response = post(EXAMPLE, iterations=200, seed=1)
        assert response.status_code == 200
        body = response.json()
        assert body["currency"] == "COP" and body["country"] == "CO"
        assert body["disclaimer"] == DISCLAIMER
        assert len(body["yearly"]["revenue"]) == 5 and len(body["yearly"]["free_cash_flow"]) == 6
        assert body["simulation"]["iterations"] == 200
        assert {c["code"] for c in body["checks"]} >= {"break_even", "survival_of_new_firms", "inflation_assumed_vs_latest"}

    def test_ledger_names_the_source_of_each_fact(self):
        ledger = {x["name"]: x for x in post(EXAMPLE, iterations=0).json()["ledger"]}
        assert ledger["minimum_wage_monthly"]["value"] == 1750905
        assert ledger["minimum_wage_monthly"]["kind"] == "fact"
        assert "Decreto 1469 de 2025" in ledger["minimum_wage_monthly"]["source"]
        assert ledger["employer_cost_factor"]["kind"] == "assumption" and "1.3301" in ledger["employer_cost_factor"]["note"]

    def test_same_seed_same_answer(self):
        first, second = post(EXAMPLE, iterations=150, seed=7).json(), post(EXAMPLE, iterations=150, seed=7).json()
        assert first["simulation"] == second["simulation"]

    def test_zero_iterations_skips_the_simulation(self):
        assert post(EXAMPLE, iterations=0).json()["simulation"] is None

    def test_country_without_a_file_is_a_422_that_lists_the_available_ones(self):
        response = post({**EXAMPLE, "country": "UY"}, iterations=0)
        assert response.status_code == 422
        assert "AR" in response.json()["detail"] and "CO" in response.json()["detail"]

    def test_unknown_field_is_rejected(self):
        assert post({**EXAMPLE, "valuation": 1}, iterations=0).status_code == 422

    def test_missing_penetration_is_rejected_because_there_is_no_default(self):
        market = {k: v for k, v in EXAMPLE["market"].items() if k != "penetration_ceiling"}
        response = post({**EXAMPLE, "market": market}, iterations=0)
        assert response.status_code == 422 and "penetration_ceiling" in response.text

    def test_required_return_not_above_growth_is_a_422_and_not_a_server_error(self):
        financing = {**EXAMPLE["financing"], "required_return": 0.02, "debt_share": 0.0}
        response = post({**EXAMPLE, "financing": financing}, iterations=0)
        assert response.status_code == 422 and "must exceed the growth rate" in response.json()["detail"]

    def test_an_absurdly_large_answer_is_a_422_and_not_a_server_error(self):
        market = {**EXAMPLE["market"], "segment_size": 10**400}
        response = CLIENT.post(
            "/api/v1/canvas/plan", content=json.dumps({**EXAMPLE, "market": market}),
            headers={"Content-Type": "application/json"}, params={"iterations": 0},
        )
        assert response.status_code == 422

    @pytest.mark.parametrize("iterations", [-1, 5001])
    def test_iterations_outside_the_allowed_range_are_rejected(self, iterations):
        assert post(EXAMPLE, iterations=iterations).status_code == 422

    @pytest.mark.parametrize("field", ["assets", "staff"])
    def test_more_than_fifty_assets_or_roles_are_rejected(self, field):
        body = {**EXAMPLE, field: [EXAMPLE[field][0]] * 51}
        assert post(body, iterations=0).status_code == 422
        assert post({**EXAMPLE, field: [EXAMPLE[field][0]] * 50}, iterations=0).status_code == 200

    def test_an_overlong_text_is_rejected(self):
        assert post({**EXAMPLE, "business_name": "x" * 501}, iterations=0).status_code == 422

    def test_error_details_do_not_expose_server_paths(self):
        for body in ({**EXAMPLE, "country": "UY"}, {**EXAMPLE, "reference_sector": "nope"}):
            assert "/Users/" not in post(body, iterations=0).text and "data/countries" not in post(body, iterations=0).text


class TestIndustryRoute:
    def test_lists_the_industries_that_enable_the_reference_checks(self):
        body = CLIENT.get("/api/v1/canvas/industries").json()
        assert "Restaurant/Dining" in body and body == sorted(body) and len(body) > 50


class TestCountryRoutes:
    def test_six_countries_are_listed_with_currency_and_review_date(self):
        body = CLIENT.get("/api/v1/canvas/countries").json()
        assert [c["country"] for c in body] == ["AR", "BR", "CL", "CO", "MX", "PE"]
        assert {c["currency"] for c in body} == {"ARS", "BRL", "CLP", "COP", "MXN", "PEN"}

    def test_country_detail_gives_each_datum_with_its_source_url(self):
        body = CLIENT.get("/api/v1/canvas/countries/co").json()
        wage = body["data"]["minimum_wage_monthly"]
        assert wage["value"] == 1750905 and wage["kind"] == "fact" and wage["as_of"] == "2026-01-01"
        assert wage["source_url"].startswith("https://")
        assert body["data"]["employer_cost_factor"]["kind"] == "assumption"

    def test_unknown_country_is_a_404(self):
        assert CLIENT.get("/api/v1/canvas/countries/zz").status_code == 404


@pytest.mark.parametrize("country", ["AR", "BR", "CL", "CO", "MX", "PE"])
def test_plan_citations_without_locator_omit_it_instead_of_printing_none(country):
    # An assumption may cite a source with no locator or date; the citation must not print Python's None.
    body = {k: v for k, v in EXAMPLE.items() if k != "reference_sector"} | {"country": country}
    response = post(body, iterations=0)
    assert response.status_code == 200
    plan = response.json()
    texts = [row["source"] for row in plan["ledger"]] + [check["reference"] for check in plan["checks"]]
    assert texts and all("None" not in text for text in texts if text)


def test_health_reports_the_version_declared_in_pyproject():
    import tomllib

    pyproject = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"))
    response = CLIENT.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["version"] == pyproject["project"]["version"]
