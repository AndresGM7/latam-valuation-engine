"""The wizard copies a few engine constants; these tests fail when the copies drift."""

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.main import app
from src.core.canvas.analysis import evaluate
from src.core.canvas.model import RelationshipType
from src.core.canvas.questionnaire import Questionnaire
from src.core.canvas.workshop_2016 import WORKSHOP_2016_TABLES

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend" / "src"


def _object_literal(source: str, name: str) -> str:
    match = re.search(rf"export const {name}\b[^=]*=\s*\{{(.*?)\n\}};", source, re.S)
    assert match, f"{name} not found"
    return match.group(1)


def _entries(body: str) -> dict[str, dict[str, float]]:
    rows = re.findall(r"(\w+):\s*\{([^}]*)\}", body)
    return {key: {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", fields)} for key, fields in rows}


def test_relation_presets_match_the_workshop_tables():
    body = _object_literal((FRONTEND / "lib" / "plan.ts").read_text(), "RELATION_PRESETS")
    expected = {
        name: {"min_days": t.min_days, "max_days": t.max_days, "share": t.share}
        for name, t in WORKSHOP_2016_TABLES.customer_relations.items()
    }
    assert _entries(body) == expected


def test_rotation_presets_match_the_workshop_tables():
    body = _object_literal((FRONTEND / "lib" / "plan.ts").read_text(), "ROTATION_PRESETS")
    expected = {
        name: {"min_days": low, "max_days": high} for name, (low, high) in WORKSHOP_2016_TABLES.inventory_days.items()
    }
    assert _entries(body) == expected


def test_results_page_labels_every_sensitivity_driver():
    example = json.loads((ROOT / "examples" / "questionnaire_lunch_shop_co.json").read_text(encoding="utf-8"))
    response = TestClient(app).post("/api/v1/canvas/plan", json=example, params={"iterations": 0})
    assert response.status_code == 200
    drivers = {row["driver"] for row in response.json()["sensitivity"]}
    source = (FRONTEND / "components" / "steps" / "ResultsStep.tsx").read_text()
    labels = re.search(r"const DRIVER_LABELS[^=]*=\s*\{(.*?)\n\};", source, re.S)
    assert labels, "DRIVER_LABELS not found"
    labelled = {key.strip('"') for key in re.findall(r'^\s*("[^"]+"|\w+):', labels.group(1), re.M)}
    assert drivers and drivers <= labelled


def _keys_of(source: str, name: str) -> set[str]:
    block = re.search(rf"export const {name}\b[^=]*=\s*\{{(.*?)\n\}};", source, re.S)
    assert block, f"{name} not found"
    return set(re.findall(r"^\s*(\w+):", block.group(1), re.M))


def test_canvas_board_places_and_names_every_check_the_engine_can_emit():
    engine = (ROOT / "src" / "core" / "canvas" / "analysis.py").read_text()
    codes = set(re.findall(r'Check\(\s*"([a-z0-9_]+)"', engine))
    assert len(codes) >= 14
    board = (FRONTEND / "components" / "CanvasBoard.tsx").read_text()
    assert _keys_of(board, "CHECK_BLOCKS") == codes
    assert _keys_of(board, "CHECK_TITLES") == codes
    blocks = re.search(r"export const CHECK_BLOCKS\b[^=]*=\s*\{(.*?)\n\};", board, re.S).group(1)
    placed = {code: set(re.findall(r'"(\w+)"', ids)) for code, ids in re.findall(r"^\s*(\w+):\s*\[([^\]]*)\]", blocks, re.M)}
    valid = {"partners", "activities", "resources", "value", "relationships", "channels", "segments", "costs", "revenue"}
    assert all(ids <= valid for ids in placed.values())
    # Checks about the whole plan (financing, inflation, survival, terminal value) sit above the board;
    # every other check must name at least one block.
    whole_plan = {
        "inflation_assumed_vs_latest", "first_year_assumed", "required_return_vs_market",
        "loan_rate_vs_published_rate", "value_mostly_after_the_horizon", "survival_of_new_firms",
    }
    assert {code for code, ids in placed.items() if not ids} == whole_plan
    titles = re.search(r"export const CHECK_TITLES\b[^=]*=\s*\{(.*?)\n\};", board, re.S).group(1)
    assert all(len(t) >= 5 for t in re.findall(r':\s*"([^"]*)"', titles))
    example = json.loads((ROOT / "examples" / "questionnaire_lunch_shop_co.json").read_text(encoding="utf-8"))
    emitted = {c["code"] for c in TestClient(app).post("/api/v1/canvas/plan", json=example, params={"iterations": 0}).json()["checks"]}
    assert emitted and emitted <= codes


def test_each_relationship_type_proposes_its_workshop_profile():
    body = _object_literal((FRONTEND / "lib" / "plan.ts").read_text(), "RELATIONSHIP_PRESET")
    mapping = dict(re.findall(r'^\s*(\w+):\s*"?(\w+)"?,', body, re.M))
    # The decision, written out: co-creation has no profile in the workshop.
    assert mapping == {
        "personal_assistance": "personal",
        "dedicated_personal_assistance": "dedicated_personal",
        "self_service": "self_service",
        "automated": "automated",
        "community": "communities",
        "co_creation": "null",
    }
    assert set(mapping) == {t.value for t in RelationshipType}
    assert {v for v in mapping.values() if v != "null"} <= set(WORKSHOP_2016_TABLES.customer_relations)


def test_results_page_names_every_part_of_the_business_model_fit():
    example = json.loads((ROOT / "examples" / "questionnaire_lunch_shop_co.json").read_text(encoding="utf-8"))
    fit = evaluate(Questionnaire.model_validate(example), iterations=0).metrics["business_model_fit"]
    parts = _keys_of((FRONTEND / "lib" / "fit.ts").read_text(), "BUSINESS_FIT_PARTS")
    assert parts == set(fit) - {"score"}
    client = (FRONTEND / "api" / "client.ts").read_text()
    typed = re.search(r"export interface BusinessModelFit \{(.*?)\n\}", client, re.S)
    assert typed and set(re.findall(r"^\s*(\w+):", typed.group(1), re.M)) == set(fit)
